#!/bin/bash
set -euo pipefail
E=evidence/m14.7-pending-r1
until [ -f "$E/runtime.exit" ];do sleep 3;done
[ "$(cat "$E/runtime.exit")" = 0 ]
bash scripts/audit-m147-pending-r1-disk.sh arm64 signature-pending > "$E/disk-audit.log" 2>&1
python3 scripts/audit-m147-pending-r1-gpt.py arm64 signature-pending >> "$E/disk-audit.log" 2>&1
python3 scripts/audit-m147-pending-r1-slots.py arm64 signature-pending >> "$E/disk-audit.log" 2>&1
L=$(losetup --find --show --read-only --partscan build/m147-r5-arm64/signature-pending.img);r=$(mktemp -d)
trap 'umount "$r" 2>/dev/null || :;losetup -d "$L";rmdir "$r"' EXIT
mount -o ro ${L}p3 "$r"
cp "$r/grub/grub.cfg" "$E/arm64-signature-pending-grub.cfg"
grep -Fq 'initrd ($bootstate)/m147-observer-initrd' "$r/grub/grub.cfg"
grep -q '^linux .* zuno.qa=1' "$r/grub/grub.cfg"
cmp "$r/m147-observer-initrd" build/m147-r5-arm64/observer-initrd.img
umount "$r";losetup -d "$L";rmdir "$r";trap - EXIT
echo 0 > "$E/audits.exit"
