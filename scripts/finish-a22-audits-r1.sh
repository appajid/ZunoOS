#!/bin/bash
set -euo pipefail
cd /mnt/zuno
for a in arm64 amd64;do
 bash scripts/audit-a22-disk-r3.sh "$a" diagnostic-r3 > "evidence/a2.2-r10/$a-diagnostic-r3-disk-audit.log" 2>&1
 echo 0 > "evidence/a2.2-r10/$a-diagnostic-r3-disk-audit.exit"
 for case in normal diagnostic-r3;do python3 scripts/audit-a22-case-root-r1.py "$a" "$case";done
done
bash scripts/stop-a22-compiler-r10.sh final-audits
