#!/bin/sh
set -eu
out=build/m12-unlock-order-diagnostic-arm64
[ ! -e "$out" ];mkdir "$out"
# This is a new diagnostic root, never a replacement for an existing backing image.
cp --sparse=always build/m12-r13-stage-arm64/stage.img "$out/rootfs.ext4"
L=$(losetup --find --show "$out/rootfs.ext4");r=$(mktemp -d)
trap 'mountpoint -q "$r"&&umount "$r"||:;losetup -d "$L";rmdir "$r"' EXIT
mount "$L" "$r"
rm -f "$r/etc/initramfs-tools/scripts/init-bottom/zuno-m12"
install -m755 config/installer/initramfs-bottom "$r/etc/initramfs-tools/scripts/init-bottom/00-zuno-m12"
chroot "$r" update-initramfs -u -k all
cp "$r/boot/zuno-vmlinuz" "$out/vmlinuz"
cp "$r/boot/initrd.img-6.12.107+deb13-arm64" "$out/initrd.img"
sync -f "$r";umount "$r";e2fsck -fn "$L"
