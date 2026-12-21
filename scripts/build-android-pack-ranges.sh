#!/bin/bash
set -euo pipefail
src=/mnt/previous/amd64/cold-r7
out=/alpha/amd64/cold-r8
(cd "$src" && sha256sum -c artifacts.sha256)
mkdir -p "$out"
test ! -e "$out/root.squashfs"
w=$(mktemp -d)
mount -t tmpfs -o size=32M tmpfs "$w"
trap 'umount -R "$w"; rmdir "$w"' EXIT
mkdir "$w"/{base,upper,work,merged,check}
mount -o loop,ro "$src/root.squashfs" "$w/base"
mount -t overlay overlay -o "lowerdir=$w/base,upperdir=$w/upper,workdir=$w/work" "$w/merged"
lib="$w/merged/usr/lib/zunoos"
for helper in verify-pack-ranges mount-app-pack; do
    install -m755 "/mnt/zuno/config/app-profiles/$helper" "$lib/$helper"
done
manifest() {
    python3 - "$@" <<'GEN'
import hashlib, os, sys
from pathlib import Path
source, pins, output = map(Path, sys.argv[1:])
size = source.stat().st_size
span = size // 4 // 4096 * 4096
full = hashlib.sha256()
parts = []
with source.open('rb') as media:
    for i in range(4):
        remaining = span if i < 3 else size - 3*span
        h = hashlib.sha256()
        while remaining:
            chunk = media.read(min(1048576, remaining))
            assert chunk
            remaining -= len(chunk)
            full.update(chunk)
            h.update(chunk)
        parts.append(h.hexdigest())
    assert not media.read(1)
header = f'{full.hexdigest()} {size}'
assert header in pins.read_text().splitlines()
output.write_text('\n'.join([header, *parts])+'\n')
GEN
}
manifest "$src/android.squashfs" "$lib/android-pack.pin" "$lib/android-pack.ranges"
# Check the packaged verifier with a non-aligned last range and damage to each range.
head -c 71091 /dev/urandom > "$w/media"
printf '%s 71091\n' "$(sha256sum "$w/media" | cut -d' ' -f1)" > "$w/pins"
manifest "$w/media" "$w/pins" "$w/ranges"
"$lib/verify-pack-ranges" "$w/media" 71091 "$w/pins" "$w/ranges"
for offset in 0 16384 32768 71090; do
    cp "$w/media" "$w/damaged"
    python3 - "$w/damaged" "$offset" <<'FLIP'
import sys
with open(sys.argv[1],'r+b') as f:
    n=int(sys.argv[2]); f.seek(n); b=f.read(1); f.seek(n); f.write(bytes([b[0]^1]))
FLIP
    if "$lib/verify-pack-ranges" "$w/damaged" 71091 "$w/pins" "$w/ranges"; then exit 1; fi
done
if "$lib/verify-pack-ranges" "$w/media" 71091 /dev/null "$w/ranges"; then exit 1; fi
echo ZUNO_RANGE_INTEGRITY_CHECKS_PASSED
mksquashfs "$w/merged" "$out/root.tmp" -comp gzip -Xcompression-level 1 -processors 2 -noappend -no-progress >/dev/null
mount -o ro,loop "$out/root.tmp" "$w/check"
for name in mount-app-pack verify-pack-ranges android-pack.pin android-pack.ranges; do cmp "$lib/$name" "$w/check/usr/lib/zunoos/$name"; done
umount "$w/check"
mv "$out/root.tmp" "$out/root.squashfs"
(cd "$out" && sha256sum root.squashfs >root.sha256)
echo ZUNO_RANGE_IMAGE_VERIFIED
