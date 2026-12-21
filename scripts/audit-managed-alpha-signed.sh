#!/bin/bash
set -euo pipefail
arch=$1
case "$arch" in amd64|arm64) ;; *) exit 2;; esac
base="/alpha/$arch"
loop=$(losetup --find --show --partscan --read-only "$base/qa-slots.img")
directory=$(mktemp -d)
cleanup() {
    if mountpoint -q "$directory"; then umount "$directory"; fi
    losetup -d "$loop"
    rmdir "$directory"
}
trap cleanup EXIT
mount -t ext2 -o ro "${loop}p3" "$directory"
env=$(grub-editenv "$directory/grub/grubenv" list)
for setting in STATE_SCHEMA=1 'ORDER=A B' A_OK=1 A_TRY=0 B_OK=1 B_TRY=0; do
    grep -Fxq "$setting" <<<"$env"
done
printf '%s\n' "$env" > "$base/signed-stopped-grubenv.txt"
echo "ALPHA_SIGNED_BOOT_STATE_OK $arch"
