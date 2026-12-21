#!/bin/bash
# Run in the project Linux builder against only the named disposable candidates.
set -euo pipefail
umask 077
case "$2" in arm64|amd64) arch=$2;; *) exit 2;; esac
base="build/a32-integrated-r1/$arch"
evidence=evidence/a3.2-integrated-r1
temp=$(mktemp -d)
loop=
cleanup() {
    if mountpoint -q "$temp"; then umount "$temp"; fi
    if [ -n "$loop" ]; then losetup -d "$loop"; fi
    rmdir "$temp"
}
trap cleanup EXIT

case "$1" in
    refusal)
        loop=$(losetup --find --show --partscan "$base/unknown-test.img")
        mount -t ext2 "${loop}p3" "$temp"
        grub-editenv "$temp/grub/grubenv" list | grep -x STATE_SCHEMA=1
        grub-editenv "$temp/grub/grubenv" set STATE_SCHEMA=99
        grub-editenv "$temp/grub/grubenv" list > "$evidence/$arch-unknown-schema-grubenv.txt"
        grep -x STATE_SCHEMA=99 "$evidence/$arch-unknown-schema-grubenv.txt"
        sync -f "$temp"
        ;;
    stopped)
        loop=$(losetup --find --show --read-only "$base/desktop-bootstate.ext2")
        mount -t ext2 -o ro "$loop" "$temp"
        grub-editenv "$temp/grub/grubenv" list > "$evidence/$arch-post-shutdown-grubenv.txt"
        ;;
    *) exit 2;;
esac
