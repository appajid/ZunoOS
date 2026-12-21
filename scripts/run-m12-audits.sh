#!/bin/bash
set -eu
for arch in arm64 amd64;do
 while [ ! -f evidence/m12/$arch-installation.json ];do sleep 2;done
 for name in installed identity-repeat;do
  if sh scripts/audit-m12-disk.sh "$arch" "$name" > evidence/m12/$arch-$name-state-audit.log 2>&1;then echo 0 > evidence/m12/$arch-$name-state-audit.exit;else c=$?;echo "$c" > evidence/m12/$arch-$name-state-audit.exit;exit "$c";fi
 done
 for name in user wrong recovery update badboot;do
  while [ ! -f evidence/m12/$arch-$name.json ];do sleep 2;done
  if sh scripts/audit-m12-disk.sh "$arch" "$name" > evidence/m12/$arch-$name-state-audit.log 2>&1 && python3 scripts/audit-m12-slots.py "$arch" "$name" >> evidence/m12/$arch-$name-state-audit.log 2>&1;then echo 0 > evidence/m12/$arch-$name-state-audit.exit;else c=$?;echo "$c" > evidence/m12/$arch-$name-state-audit.exit;exit "$c";fi
 done
done
echo M12_INDEPENDENT_AUDITS_PASS
