#!/bin/bash
set -euo pipefail
arch=$1
out=/alpha/r7/$arch; base=/alpha/r6/$arch
mkdir -p "$out"
work=$(mktemp -d)
mount -t tmpfs -o size=1600M tmpfs "$work"
trap 'umount -R "$work"; rmdir "$work"' EXIT
mkdir "$work"/{lower,merged,upper,owork,ir}
mount -o loop,ro "$base/root.squashfs" "$work/lower"
mount -t overlay overlay -o "lowerdir=$work/lower,upperdir=$work/upper,workdir=$work/owork" "$work/merged"
r=$work/merged; ir=$work/ir
unmkinitramfs "$r/boot/zuno-initrd" "$ir"
core=$ir; test ! -d "$ir/main" || core=$ir/main
f=$(find "$core" -path '*/init-bottom/00-zuno-m12' -type f -print -quit)
test -n "$f"
# Record module-loader results only. No unlock data or disk keys are read.
python3 - "$f" <<'PY'
from pathlib import Path
import sys
p=Path(sys.argv[1]);s=p.read_text();i=s.index('modprobe dm_crypt')
s=s[:i]+'''echo ZUNO_EARLY_CRYPTO_BEGIN > /dev/console
{ uname -r; modprobe -v dm_crypt; echo "loader_rc=$?"; cat /proc/modules; dmesg | grep -iE 'module|symbol|dm.crypt|crypto' | tail -65; } >/dev/console 2>&1
'''+s[i:]
p.write_text(s)
PY
archive=$work/initrd; : > "$archive"
if test -d "$ir/main"; then
    for early in "$ir"/early*; do test ! -d "$early" || (cd "$early" && find . -print0 | cpio --quiet -o --null -H newc) >> "$archive"; done
fi
(cd "$core" && find . -print0 | cpio --quiet -o --null -H newc | gzip -5) >> "$archive"
install -m644 "$archive" "$r/boot/initrd.img-7.3.4-zuno-m12"
ln -f "$r/boot/initrd.img-7.3.4-zuno-m12" "$r/boot/zuno-initrd"
for platform in android windows; do ln -sf "../../r3/$arch/$platform.squashfs" "$out/$platform.squashfs"; done
mksquashfs "$r" "$out/root.tmp" -comp gzip -Xcompression-level 1 -processors 2 -noappend -no-progress >/dev/null
mv "$out/root.tmp" "$out/root.squashfs"
echo "APP_EARLY_CRYPTO_TRACE_BUILT $arch"
