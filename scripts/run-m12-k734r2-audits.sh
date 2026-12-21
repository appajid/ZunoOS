#!/bin/bash
set -eu
E=evidence/m12-k734r2
for arch in arm64 amd64;do
 until [ -f "$E/$arch-installation.json" ];do sleep 2;done
 for name in installed identity-repeat;do
  if sh scripts/audit-m12-k734r2-disk.sh "$arch" "$name" > "$E/$arch-$name-state-audit.log" 2>&1;then echo 0 > "$E/$arch-$name-state-audit.exit";else c=$?;echo "$c" > "$E/$arch-$name-state-audit.exit";exit "$c";fi
 done
 for name in user wrong recovery update badboot unlock-interrupted;do
  until [ -f "$E/$arch-$name.json" ];do sleep 2;done
  if sh scripts/audit-m12-k734r2-disk.sh "$arch" "$name" > "$E/$arch-$name-state-audit.log" 2>&1 && python3 scripts/audit-m12-k734r2-slots.py "$arch" "$name" >> "$E/$arch-$name-state-audit.log" 2>&1;then echo 0 > "$E/$arch-$name-state-audit.exit";else c=$?;echo "$c" > "$E/$arch-$name-state-audit.exit";exit "$c";fi
 done
done
echo M12_K734_INDEPENDENT_AUDITS_PASS
