#!/bin/bash
set -euo pipefail
arch=$1
case "$arch" in arm64|amd64) ;; *) exit 2;; esac
store=evidence/a3.3-ca-replacement-r1
test -s "$store/$arch-slots.json"
base="build/a33-ca-replacement-r1/$arch"
dir=$(mktemp -d)
loop=$(losetup --find --show --partscan --read-only "$base/slots-test.img")
cleanup() {
    if mountpoint -q "$dir"; then umount "$dir"; fi
    losetup -d "$loop"
    rmdir "$dir"
}
trap cleanup EXIT
mount -t ext2 -o ro "${loop}p3" "$dir"
grub-editenv "$dir/grub/grubenv" list > "$store/$arch-stopped-grubenv.txt"
for entry in STATE_SCHEMA=1 'ORDER=A B' A_OK=1 A_TRY=0 B_OK=1 B_TRY=0; do
    grep -Fx "$entry" "$store/$arch-stopped-grubenv.txt"
done
