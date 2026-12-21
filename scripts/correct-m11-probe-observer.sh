#!/bin/sh
set -eu
arch=$1;out=build/m11-probe-$arch;disk=$out/rootfs.ext4;[ "$arch" != amd64 ] || disk=$out/zunoos-m8-thinkpad-bios.img
L=$(losetup --find --show --partscan "$disk");p=$L;[ "$arch" != amd64 ] || p=${L}p1;r=$(mktemp -d)
trap 'mountpoint -q "$r" && umount "$r" || :;losetup -d "$L";rmdir "$r"' EXIT
mount "$p" "$r"
rm "$r/etc/systemd/system/multi-user.target.wants/m110-test-agent.service"
install -m755 tests/m11/agent.sh "$r/usr/lib/zunoos/m11-test-agent"
sync -f "$r";umount "$r";e2fsck -fn "$p";echo M11_SINGLE_OBSERVER_READY "$arch"
