#!/bin/sh
set -eu
arch=$1;case "$arch" in arm64)disk=rootfs.ext4;;amd64)disk=zunoos-m8-thinkpad-bios.img;;*)exit 64;;esac
out=$(readlink -f "build/m10.10-r4-$arch");[ -f "$out/.fresh-auth-budget" ]
L=$(losetup --find --show --partscan "$out/$disk");p=$L;[ "$arch" != amd64 ] || p=${L}p1
r=$(mktemp -d);trap 'mountpoint -q "$r" && umount "$r" || :;losetup -d "$L";rmdir "$r"' EXIT
mount "$p" "$r"
[ "$(sha256sum "$r/usr/lib/zunoos/zuno-shell" | cut -d' ' -f1)" = "$(sha256sum "build/m10.10-r3-$arch-bin/zuno-settings" | cut -d' ' -f1)" ]
cp "$r/etc/systemd/system/zuno-unlock@.service" "$out/auth-budget-before.service"
install -m644 config/desktop/zuno-unlock@.service "$r/etc/systemd/system/zuno-unlock@.service"
# Patch only the on-demand auth budget; no app, service binary or personal data change.
cp "$r/etc/systemd/system/zuno-unlock@.service" "$out/auth-budget-after.service"
sync;umount "$r";e2fsck -fn "$p";rm "$out/.fresh-auth-budget"
sha256sum "$out/$disk" > "$out/image.sha256"
echo M110_AUTH_BUDGET_PATCHED "$arch"
