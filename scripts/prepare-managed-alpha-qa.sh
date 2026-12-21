#!/bin/bash
set -euo pipefail
arch=$1
case "$arch" in amd64) console=ttyS0;; arm64) console=ttyAMA0;; *) exit 2;; esac
out="/alpha/$arch"
repo=/mnt/zuno
python3 "$repo/scripts/patch-ca-rescue-template.py" "$out/qa-slots.img" \
    "$out/managed-alpha.squashfs" "$repo/evidence/c2-r1/$arch-corrected-template.json"
loop=$(losetup --find --show --partscan "$out/qa-slots.img")
dir=$(mktemp -d)
cleanup() {
    if mountpoint -q "$dir"; then umount "$dir"; fi
    losetup -d "$loop"
    rmdir "$dir"
}
trap cleanup EXIT
mount -t ext2 "${loop}p3" "$dir"
cfg="$dir/grub/grub.cfg"
# Expose the existing systemd debug shell only on this disposable QA clone.
# The embedded rescue template and normal root images do not use this file.
test "$(grep -c '^linux .*rauc.slot=' "$cfg")" -eq 1
sed -i "/^linux .*rauc.slot=/ s|\$| systemd.debug_shell=$console systemd.mask=serial-getty@$console.service|" "$cfg"
grub-script-check "$cfg"
grub-editenv "$dir/grub/grubenv" set STATE_SCHEMA=1 'ORDER=A B' A_OK=1 A_TRY=0 B_OK=1 B_TRY=0
sync -f "$dir"
echo "ALPHA_QA_READY $arch"
