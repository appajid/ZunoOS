#!/bin/bash
set -euo pipefail
cd /mnt/zuno
python3 scripts/build-a22-health-observer-r1.py arm64
D=build/a22-health-r1-arm64
L=$(losetup --find --show --partscan "$D/diagnostic.img");r=$(mktemp -d)
cleanup(){ if mountpoint -q "$r";then umount "$r";fi;losetup -d "$L";rmdir "$r";};trap cleanup EXIT
mount "${L}p3" "$r"
cp "$D/observer-initrd.img" "$r/a22-health-initrd"
sed -i 's@initrd ($sysroot)/boot/zuno-initrd@initrd ($bootstate)/a22-health-initrd@;/^linux /s/$/ zuno.qa=1/' "$r/grub/grub.cfg"
sync -f "$r";cleanup;trap - EXIT
echo A22_HEALTH_INSPECTION_READY
