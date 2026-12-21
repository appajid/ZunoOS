#!/bin/bash
set -eu
for a in arm64 amd64;do for c in user recovery update badboot signature-rejected normal-plain normal-flag normal-gallery-supported;do
  if [ "$a" = amd64 ];then case "$c" in badboot) c=$c-r3;;update|signature-rejected) c=$c-r2;;esac;fi
 until [ -f evidence/m15.1-r6/$a-$c-audit.exit ];do sleep 3;done
 [ "$(cat evidence/m15.1-r6/$a-$c-audit.exit)" = 0 ]
 L=$(losetup --find --show --read-only --partscan build/m151-r6-$a/$c.img);r=$(mktemp -d)
 trap 'umount "$r" 2>/dev/null||:;losetup -d "$L";rmdir "$r"' EXIT
 mount -o ro ${L}p3 "$r"
 cp "$r/grub/grub.cfg" evidence/m15.1-r6/$a-$c-grub.cfg
 if [[ "$c" = normal-* ]];then grep -Fq 'initrd ($sysroot)/boot/zuno-initrd' "$r/grub/grub.cfg";else grep -Fq 'initrd ($bootstate)/m147-observer-initrd' "$r/grub/grub.cfg";cmp "$r/m147-observer-initrd" build/m151-r6-$a/observer-initrd.img;fi
 if [ "$c" = normal-plain ] || [ "$c" = normal-gallery-supported ];then ! grep -q 'zuno.qa=1' "$r/grub/grub.cfg";else grep -q '^linux .* zuno.qa=1' "$r/grub/grub.cfg";fi
 ! grep -Eq 'zuno.m13|m13-initrd' "$r/grub/grub.cfg"
 umount "$r";losetup -d "$L";rmdir "$r";trap - EXIT
 echo 0 > evidence/m15.1-r6/$a-$c-grub-audit.exit
done;done
