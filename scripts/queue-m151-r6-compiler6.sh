#!/bin/bash
set -euo pipefail
E=evidence/m15.1-r6
bash scripts/prepare-m151-r6-retry-cases.sh amd64 > "$E/amd64-retry-case-prepare.log" 2>&1
if bash scripts/audit-m151-r6-queue4.sh > "$E/compiler-audits-r5.log" 2>&1;then echo 0 > "$E/compiler-continuation.exit";echo 0 > "$E/compiler-audit-queue.exit";else echo $? > "$E/compiler-continuation.exit";exit 1;fi
