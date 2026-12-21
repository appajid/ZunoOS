#!/bin/bash
set -euo pipefail
E=evidence/m15.2-r1
for a in arm64 amd64;do
 until [ -f "$E/$a-runtime-r2.exit" ];do sleep 3;done
 [ "$(cat "$E/$a-runtime-r2.exit")" = 0 ]
done
for a in arm64 amd64;do
 for c in normal-plain-r2 user;do
  sh scripts/audit-m152-disk-r2.sh "$a" "$c" > "$E/$a-$c-audit.log" 2>&1
  python3 scripts/audit-m152-gpt-r1.py "$a" "$c" >> "$E/$a-$c-audit.log" 2>&1
  python3 scripts/audit-m152-slots-r1.py "$a" "$c" >> "$E/$a-$c-audit.log" 2>&1
  echo 0 > "$E/$a-$c-audit.exit"
  L=$(losetup --find --show --read-only --partscan build/m152-r1-$a/$c.img);r=$(mktemp -d)
  mount -o ro ${L}p3 "$r";trap 'umount "$r";losetup -d "$L";rmdir "$r"' EXIT
  cp "$r/grub/grub.cfg" "$E/$a-$c-grub.cfg"
  if [[ "$c" = normal-* ]];then
   grep -Fq 'initrd ($sysroot)/boot/zuno-initrd' "$r/grub/grub.cfg";! grep -q zuno.qa=1 "$r/grub/grub.cfg"
  else
   grep -Fq 'initrd ($bootstate)/m147-observer-initrd' "$r/grub/grub.cfg";grep -q zuno.qa=1 "$r/grub/grub.cfg";cmp "$r/m147-observer-initrd" build/m152-r1-$a/observer-initrd.img
  fi
  umount "$r";losetup -d "$L";rmdir "$r";trap - EXIT
  echo 0 > "$E/$a-$c-grub-audit.exit"
 done
 python3 scripts/audit-m152-root-r2.py "$a" > "$E/$a-root-audit.log" 2>&1
 echo 0 > "$E/$a-root-audit.exit"
done
echo 0 > "$E/all-audits.exit"
echo M152_ALL_AUDITS_PASS
