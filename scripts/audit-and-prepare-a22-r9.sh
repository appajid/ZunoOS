#!/bin/bash
set -euo pipefail
cd /mnt/zuno
for a in arm64 amd64;do
 python3 scripts/audit-a22-root-r8.py "$a" > evidence/a2.2-r8/$a-root-audit.log 2>&1
 echo 0 > evidence/a2.2-r8/$a-root-audit.exit
done
bash scripts/prepare-a22-qualification-r9.sh > evidence/a2.2-r9/preparation.log 2>&1
