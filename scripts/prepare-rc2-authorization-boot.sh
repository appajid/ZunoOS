#!/bin/bash
set -euo pipefail
arch=$1
case "$arch" in amd64) console=ttyS0;; arm64) console=ttyAMA0;; *) exit 2;; esac
cd "/alpha/$arch"
test ! -e qa-boot.ext2
cp qa-boot.original.ext2 qa-boot.ext2
point=$(mktemp -d)
cleanup() {
    if mountpoint -q "$point"; then umount "$point"; fi
    rmdir "$point"
}
trap cleanup EXIT
mount -t ext2 -o loop qa-boot.ext2 "$point"
cfg="$point/grub/grub.cfg"
test "$(grep -c '^linux .*rauc.slot=' "$cfg")" = 1
test "$(grep -c 'systemd.debug_shell' "$cfg" || true)" = 0
sed -i "/^linux .*rauc.slot=/ s|\$| systemd.debug_shell=$console systemd.mask=serial-getty@$console.service|" "$cfg"
grub-script-check "$cfg"
sync -f "$point"
echo "ALPHA_RC2_AUTH_BOOT_READY $arch"
