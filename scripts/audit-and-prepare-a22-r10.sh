#!/bin/bash
set -euo pipefail
cd /mnt/zuno
for a in arm64 amd64;do
 for case in installed normal;do
  bash scripts/audit-a22-disk-r2.sh "$a" "$case" > "evidence/a2.2-r10/$a-$case-disk-audit.log" 2>&1
  echo 0 > "evidence/a2.2-r10/$a-$case-disk-audit.exit"
 done
done
bash scripts/prepare-a22-qualification-r10.sh > evidence/a2.2-r10/preparation.log 2>&1
