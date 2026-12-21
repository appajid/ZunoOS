#!/bin/bash
# Inspect only a stopped disposable A/B qualification image.
set -euo pipefail
arch=$1
case "$arch" in arm64|amd64) ;; *) exit 2;; esac
evidence=evidence/a3.3-convergence-r1
test -s "$evidence/$arch-slots.json"
image="build/a33-convergence-r1/$arch/slots-test.img"
loop=$(losetup --find --show --partscan --read-only "$image")
dir=$(mktemp -d)
cleanup() {
    if mountpoint -q "$dir"; then umount "$dir"; fi
    losetup -d "$loop"
    rmdir "$dir"
}
trap cleanup EXIT
mount -t ext2 -o ro "${loop}p3" "$dir"
grub-editenv "$dir/grub/grubenv" list > "$evidence/$arch-stopped-grubenv.txt"
for entry in STATE_SCHEMA=1 'ORDER=A B' A_OK=1 A_TRY=0 B_OK=1 B_TRY=0; do
    grep -Fx "$entry" "$evidence/$arch-stopped-grubenv.txt"
done
