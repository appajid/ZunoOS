#!/bin/bash
set -eu
for a in arm64 amd64;do for c in user recovery update badboot module-reload signature-rejected stalled-update interrupted-update;do
 until [ -f evidence/m14.2-r2/$a-$c-audit.exit ];do sleep 3;done
 [ "$(cat evidence/m14.2-r2/$a-$c-audit.exit)" = 0 ]
 L=$(losetup --find --show --read-only --partscan build/m142-r2-$a/$c.img);r=$(mktemp -d)
 trap 'umount "$r" 2>/dev/null||:;losetup -d "$L";rmdir "$r"' EXIT
 mount -o ro ${L}p3 "$r"
 cp "$r/grub/grub.cfg" evidence/m14.2-r2/$a-$c-grub.cfg
 grep -Fq 'initrd ($sysroot)/boot/zuno-initrd' "$r/grub/grub.cfg"
 ! grep -Eq 'zuno.m13|m13-initrd' "$r/grub/grub.cfg"
 umount "$r";losetup -d "$L";rmdir "$r";trap - EXIT
 echo 0 > evidence/m14.2-r2/$a-$c-grub-audit.exit
done;done
