#!/bin/bash
set -euo pipefail
E=evidence/m15.1-r6
bash scripts/prepare-m151-r6-ack3-cases.sh amd64 > "$E/amd64-ack3-case-prepare.log" 2>&1
if bash scripts/audit-m151-r6-queue5.sh > "$E/compiler-audits-r6.log" 2>&1;then echo 0 > "$E/compiler-continuation2.exit";echo 0 > "$E/compiler-audit-queue.exit";else echo $? > "$E/compiler-continuation2.exit";exit 1;fi
