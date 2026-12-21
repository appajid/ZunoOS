#!/bin/sh
set -eu
arch=$1;case "$arch" in arm64)disk=rootfs.ext4;;amd64)disk=zunoos-m8-thinkpad-bios.img;;*)exit 64;;esac
out=$(readlink -f "build/m10.10-r5-$arch");[ -f "$out/.fresh-auth-final" ]
L=$(losetup --find --show --partscan "$out/$disk");p=$L;[ "$arch" != amd64 ] || p=${L}p1
r=$(mktemp -d);trap 'mountpoint -q "$r" && umount "$r" || :;losetup -d "$L";rmdir "$r"' EXIT
mount "$p" "$r"
python3 scripts/m103-user-tree.py "$r/var/lib/zuno-user" "$out/user-before.json"
install -m755 "build/m10.10-r5-$arch-bin/zuno-unlock" "$r/usr/lib/zunoos/zuno-unlock"
cmp config/desktop/zuno-unlock@.service "$r/etc/systemd/system/zuno-unlock@.service"
python3 scripts/m103-user-tree.py "$r/var/lib/zuno-user" "$out/user-after.json";cmp "$out/user-before.json" "$out/user-after.json"
sync;umount "$r";e2fsck -fn "$p";rm "$out/.fresh-auth-final"
sha256sum "$out/$disk" > "$out/image.sha256"
echo M110_AUTH_FINAL_IMAGE "$arch"
