#!/bin/sh
set -eu
L=$(losetup --find --show build/m11-translation-arm64/rootfs.ext4);r=$(mktemp -d)
trap 'mountpoint -q "$r" && umount "$r" || :;losetup -d "$L";rmdir "$r"' EXIT
mount "$L" "$r"
sed -i 's/Type=oneshot/Type=exec/' "$r/etc/systemd/system/zuno-m11-translation.service"
systemd-analyze --root="$r" verify zuno-m11-translation.service
sync -f "$r";umount "$r";e2fsck -fn "$L"
