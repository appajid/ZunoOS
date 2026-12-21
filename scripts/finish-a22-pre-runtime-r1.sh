#!/bin/bash
set -euo pipefail
cd /mnt/zuno
bash scripts/prepare-a22-diagnostics-r3.sh > evidence/a2.2-r2/diagnostics-prepare.log 2>&1
for a in arm64 amd64;do
 python3 scripts/audit-a22-root-r1.py "$a" > "evidence/a2.2-r2/$a-root-audit.log" 2>&1
done
bash scripts/stop-a22-compiler-r2.sh pre-runtime
