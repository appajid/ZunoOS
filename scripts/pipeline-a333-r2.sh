#!/bin/bash
set -euo pipefail
cd /mnt/zuno
bash scripts/regression-a333-r2.sh > evidence/a3.3.3-r1/regression.log 2>&1
bash scripts/inspect-a333-r2.sh > evidence/a3.3.3-r1/native-inspection.log 2>&1
python3 scripts/prepare-a333-r2.py > evidence/a3.3.3-r1/prepare.log 2>&1
echo A333_CORRECTED_ROOTS_READY
