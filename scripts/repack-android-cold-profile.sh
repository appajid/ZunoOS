#!/bin/bash
# Re-encode the verified x86 desktop media; fail closed on content or metadata differences.
set -euo pipefail
arch=$1
test "$arch" = amd64
if [ "${2:-}" = bytecode ]; then
    base=/alpha/$arch/cold-r4
    old=$base/android.squashfs
    out=/alpha/$arch/cold-r5
else
    old=/mnt/previous/$arch/android.squashfs
    base=/alpha/$arch/cold-r3
    out=/alpha/$arch/cold-r4
fi
mkdir -p "$out"
test ! -e "$out/root.squashfs"
w=$(mktemp -d)
mount -t tmpfs -o size=32M tmpfs "$w"
trap 'umount -R "$w"; rmdir "$w"' EXIT
mkdir "$w"/{root,original,new,upper,work,merged,check}
if [ -f "$base/artifacts.sha256" ]; then
    (cd "$base" && sha256sum -c artifacts.sha256)
else
    (cd "$base" && sha256sum -c root.sha256)
fi
mount -o ro,loop "$base/root.squashfs" "$w/root"
pin=usr/lib/zunoos/android-pack.pin
read -r digest bytes < <(tail -1 "$w/root/$pin")
test "$(stat -c %s "$old")" = "$bytes"
echo "$digest  $old" | sha256sum -c -
mount -o ro,loop "$old" "$w/original"
original=$w/original
if [ "${2:-}" = bytecode ]; then
    # Let the actual shipped x86 interpreter cache the modules it imports.
    # Copy only bytecode for source modules supplied by this pack.
    mkdir "$w"/{python,pyupper,pywork,cache,cachework,cached}
    mount -t overlay overlay -o "lowerdir=$original:$w/root,upperdir=$w/pyupper,workdir=$w/pywork" "$w/python"
    chroot "$w/python" /usr/bin/python3 -c 'import sys; sys.path.insert(0,"/usr/lib/waydroid"); import tools.actions.app_manager, tools.actions.container_manager, tools.actions.session_manager, tools.actions.initializer'
    python3 - "$w/pyupper" "$w/cache" "$original" <<'PYC'
from pathlib import Path
import importlib.util, os, shutil, sys
upper, cache, original = map(Path, sys.argv[1:])
count = 0
for file in upper.rglob('*.pyc'):
    rel = file.relative_to(upper)
    source = Path(importlib.util.source_from_cache(str(rel)))
    if not (original/source).is_file() or (original/rel).exists():
        continue
    assert file.read_bytes()[8:16] == (int((original/source).stat().st_mtime) & 0xffffffff).to_bytes(4, 'little') + ((original/source).stat().st_size & 0xffffffff).to_bytes(4, 'little')
    target = cache / rel
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(file,target)
    when = int((original/source).stat().st_mtime)
    os.utime(target, (when,when))
    count += 1
assert count > 0
print('PRECOMPILED_MODULES', count)
PYC
    # Overlay upper directories also supply directory metadata. Preserve the
    # immutable pack's attributes for every pre-existing parent.
    while IFS= read -r -d '' dir; do
        rel=${dir#"$w/cache"}
        if [ -d "$original$rel" ]; then
            chmod --reference="$original$rel" "$dir"
            chown --reference="$original$rel" "$dir"
            touch -r "$original$rel" "$dir"
        else
            touch -r "$original$(dirname "$rel")" "$dir"
        fi
    done < <(find "$w/cache" -type d -print0)
    mount -t overlay overlay -o "lowerdir=$original,upperdir=$w/cache,workdir=$w/cachework" "$w/cached"
    original=$w/cached
fi
archive=$out/android.tmp
if [ "${2:-}" = bytecode ]; then archive=$out/android-bytecode-v2.tmp; fi
if [ ! -e "$archive" ]; then
    mksquashfs "$original" "$archive" -comp zstd -Xcompression-level 6 -b 64K -processors 2 -noappend -no-progress
fi
mount -o ro,loop "$archive" "$w/new"
diff -qr --no-dereference "$original" "$w/new"
for tree in "$original" "$w/new"; do
    (cd "$tree" && find . -xdev -printf '%P\t%m\t%U\t%G\t%y\t%T@\0' | LC_ALL=C sort -z) > "$tree.meta"
done
cmp "$original.meta" "$w/new.meta"
# SquashFS can return EOPNOTSUPP for listxattr when the image has no
# attribute table. Inspect both superblocks before using the mounted API.
if python3 - "$old" "$archive" <<'NO_XATTR'
import struct, sys
def absent(path):
    with open(path, 'rb') as f:
        sb = f.read(96)
    assert sb[:4] == b'hsqs'
    return struct.unpack_from('<Q', sb, 56)[0] == (1 << 64) - 1
sys.exit(0 if all(absent(p) for p in sys.argv[1:]) else 1)
NO_XATTR
then
    echo BOTH_XATTR_TABLES_ABSENT
else
python3 - "$original" "$w/new" <<'XATTR'
import os, sys
from pathlib import Path
old, new = map(Path, sys.argv[1:])
for path in (old, *old.rglob('*')):
    copy = new / path.relative_to(old)
    def xattrs(p):
        return {k: os.getxattr(p,k,follow_symlinks=False)
                for k in os.listxattr(p,follow_symlinks=False)}
    if xattrs(path) != xattrs(copy):
        raise ValueError(f'Extended attributes differ: {path}')
XATTR
fi
umount "$w/new"
mv "$archive" "$out/android.squashfs"
mount -t overlay overlay -o "lowerdir=$w/root,upperdir=$w/upper,workdir=$w/work" "$w/merged"
helper=usr/lib/zunoos/mount-app-pack
install -m755 /mnt/zuno/config/app-profiles/mount-app-pack "$w/merged/$helper"
printf '%s %s\n' "$(sha256sum "$out/android.squashfs" | cut -d' ' -f1)" "$(stat -c %s "$out/android.squashfs")" >> "$w/merged/$pin"
mksquashfs "$w/merged" "$out/root.tmp" -comp gzip -Xcompression-level 1 -processors 2 -noappend -no-progress >/dev/null
mount -o ro,loop "$out/root.tmp" "$w/check"
cmp "$w/merged/$pin" "$w/check/$pin"
cmp "$w/merged/$helper" "$w/check/$helper"
# Exercise both pins and a same-size digest mismatch on isolated regular media.
# The two source packs were already compared byte-for-byte as mounted trees.
unshare -m bash -eu -s -- "$w/check" "$w" <<'PINTEST'
mount --make-rprivate /
root=$1
scratch=$2
mkdir -p /state /usr/lib/zunoos /run/zuno-android-pack
mount -t tmpfs tmpfs /state
mount -t tmpfs tmpfs /usr/lib/zunoos
mkdir -m700 /state/compat-media
mkdir "$scratch/fixture"
for label in old new; do
    printf '%s\n' "$label" > "$scratch/fixture/data"
    mksquashfs "$scratch/fixture" "$scratch/$label.sq" -processors 1 -noappend -no-progress >/dev/null
    printf '%s %s\n' "$(sha256sum "$scratch/$label.sq" | cut -d' ' -f1)" "$(stat -c %s "$scratch/$label.sq")" >> /usr/lib/zunoos/android-pack.pin
done
for label in old new; do
    install -m400 "$scratch/$label.sq" /state/compat-media/android.squashfs
    "$root/usr/lib/zunoos/mount-app-pack" android
    test "$(cat /run/zuno-android-pack/data)" = "$label"
    umount /run/zuno-android-pack
done
python3 -c "from pathlib import Path; p=Path('/state/compat-media/android.squashfs'); b=bytearray(p.read_bytes()); b[100]^=1; p.write_bytes(b)"
if "$root/usr/lib/zunoos/mount-app-pack" android; then exit 1; fi
! mountpoint -q /run/zuno-android-pack
echo PIN_PAIR_AND_REFUSAL_PASSED
PINTEST
umount "$w/check"
mv "$out/root.tmp" "$out/root.squashfs"
(cd "$out" && sha256sum android.squashfs root.squashfs > artifacts.sha256)
echo ZUNO_COLD_PROFILE_VERIFIED
