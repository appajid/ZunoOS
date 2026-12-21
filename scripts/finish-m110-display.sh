#!/bin/sh
set -eu
arch=$1;kind=$2;out=$(readlink -f "build/m10.10-display-$kind-$arch")
[ ! -e "$out/$arch-display-$kind.qcow2" ]
case "$arch" in arm64)disk=rootfs.ext4;;amd64)disk=zunoos-m8-thinkpad-bios.img;;*)exit 64;;esac
L=$(losetup --find --show --partscan "$out/$disk");p=$L;[ "$arch" != amd64 ] || p=${L}p1
r=$(mktemp -d);trap 'mountpoint -q "$r" && umount "$r" || :;losetup -d "$L";rmdir "$r"' EXIT
mount "$p" "$r";install -m644 config/desktop/zuno-unlock@.service "$r/etc/systemd/system/zuno-unlock@.service";sync;umount "$r";e2fsck -fn "$p"
echo M110_DISPLAY_AUTH_BUDGET_FIXED "$arch" "$kind"
