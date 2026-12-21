#!/bin/bash
set -euo pipefail
E=evidence/m15.1-r5
[ -f "$E/compiler-loop-default-baseline.json" ]
if bash scripts/build-m151-r5-queue2.sh > "$E/compiler-build-r2.log" 2>&1;then echo 0 > "$E/compiler-build-r2.exit";else echo $? > "$E/compiler-build-r2.exit";exit 1;fi
if bash scripts/audit-m151-r5-queue.sh > "$E/compiler-audits.log" 2>&1;then echo 0 > "$E/compiler-audit-queue.exit";else echo $? > "$E/compiler-audit-queue.exit";exit 1;fi
