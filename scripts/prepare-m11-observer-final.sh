#!/bin/sh
set -eu
arch=$1;case "$arch" in arm64)dir=build/m11-final-arm64;disk=rootfs.ext4;;amd64)dir=build/m11-quiet-amd64;disk=zunoos-m8-thinkpad-bios.img;;*)exit 64;;esac
! find "$dir" -maxdepth 1 -name '*.qcow2' -print | grep -q .
L=$(losetup --find --show --partscan "$dir/$disk");p=$L;[ "$arch" != amd64 ] || p=${L}p1;r=$(mktemp -d)
trap 'mountpoint -q "$r" && umount "$r" || :;losetup -d "$L";rmdir "$r"' EXIT
mount "$p" "$r";install -m755 tests/m11/agent.sh "$r/usr/lib/zunoos/m11-test-agent"
chroot "$r" /usr/lib/systemd/systemd-update-done
sync -f "$r";umount "$r";e2fsck -fn "$p"
