#!/bin/bash
set -euo pipefail
cd /mnt/zuno
for a in arm64 amd64;do
 d=build/a22-r8-$a
 L=$(losetup --find --show --partscan "$d/diagnostic-r3.img");r=$(mktemp -d)
 cleanup(){ if mountpoint -q "$r";then umount "$r";fi;losetup -d "$L";rmdir "$r";};trap cleanup EXIT
 mount "${L}p3" "$r"
 cp "$d/observer-initrd.img" "$r/a22-observer-initrd";cmp "$d/observer-initrd.img" "$r/a22-observer-initrd"
 sed -i 's@initrd ($sysroot)/boot/zuno-initrd@initrd ($bootstate)/a22-observer-initrd@;/^linux /s/$/ zuno.qa=1/' "$r/grub/grub.cfg"
 sync -f "$r";cleanup;trap - EXIT
 echo 0 > evidence/a2.2-r10/$a-tools-ready.exit
done
bash scripts/stop-a22-compiler-r10.sh pre-runtime
