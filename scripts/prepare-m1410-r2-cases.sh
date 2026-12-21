#!/bin/bash
set -euo pipefail
a=$1;E=evidence/m14.10-r2;D=build/m1410-r2-$a
until [ -f "$E/$a-case-clones.exit" ];do sleep 3;done
[ "$(cat "$E/$a-case-clones.exit")" = 0 ]
for c in user recovery update badboot signature-rejected normal-flag;do
 L=$(losetup --find --show --partscan "$D/$c.img");r=$(mktemp -d)
 mount "${L}p3" "$r";trap 'umount "$r";losetup -d "$L";rmdir "$r"' EXIT
 if [ "$c" != normal-flag ];then
  cp "$D/observer-initrd.img" "$r/m147-observer-initrd"
  sed -i 's@initrd ($sysroot)/boot/zuno-initrd@initrd ($bootstate)/m147-observer-initrd@' "$r/grub/grub.cfg"
 fi
 sed -i '/^linux /s/$/ zuno.qa=1/' "$r/grub/grub.cfg"
 sync -f "$r";umount "$r";losetup -d "$L";rmdir "$r";trap - EXIT
done
echo 0 > "$E/$a-cases-ready.exit"
