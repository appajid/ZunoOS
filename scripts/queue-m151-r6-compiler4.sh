#!/bin/bash
set -euo pipefail
E=evidence/m15.1-r6
[ -f "$E/compiler-loop-default-baseline.json" ]
if bash scripts/build-m151-r6-queue4.sh > "$E/compiler-build-r4.log" 2>&1;then echo 0 > "$E/compiler-build-r4.exit";else echo $? > "$E/compiler-build-r4.exit";exit 1;fi
if bash scripts/audit-m151-r6-queue2.sh > "$E/compiler-audits-r3.log" 2>&1;then echo 0 > "$E/compiler-audit-queue.exit";else echo $? > "$E/compiler-audit-queue.exit";exit 1;fi
