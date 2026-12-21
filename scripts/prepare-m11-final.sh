#!/bin/sh
set -eu
arch=$1;case "$arch" in arm64|amd64);;*)exit 64;;esac
image=build/m11-final-$arch/rootfs.ext4;[ "$arch" != amd64 ] || image=build/m11-final-$arch/zunoos-m8-thinkpad-bios.img
L=$(losetup --find --show --partscan "$image");p=$L;[ "$arch" != amd64 ] || p=${L}p1;r=$(mktemp -d)
trap 'mountpoint -q "$r" && umount "$r" || :;losetup -d "$L";rmdir "$r"' EXIT
mount "$p" "$r"
if [ "$arch" = arm64 ];then
 install -m755 build/m11-final-bin-arm64/zuno-compat build/m11-final-bin-arm64/zuno-controls "$r/usr/lib/zunoos/"
fi
install -m755 tests/m11/agent.sh "$r/usr/lib/zunoos/m11-test-agent"
chroot "$r" /sbin/ldconfig -X
chroot "$r" /usr/lib/systemd/systemd-update-done
sync -f "$r";umount "$r";e2fsck -fn "$p"
