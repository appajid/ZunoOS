#!/bin/bash
set -eu
until [ -f evidence/m13-r7/arm64-audit.exit ];do sleep 5;done
[ "$(cat evidence/m13-r7/arm64-audit.exit)" = 0 ]
E=evidence/m13-r10
until [ -f "$E/amd64-runtime.exit" ];do sleep 5;done
if sh scripts/audit-m13-uart-disk.sh amd64 > "$E/amd64-disk-audit.log" 2>&1 && python3 scripts/audit-m13-uart-image.py amd64 >> "$E/amd64-disk-audit.log" 2>&1;then echo 0 > "$E/amd64-audit.exit";else c=$?;echo "$c" > "$E/amd64-audit.exit";exit "$c";fi
echo M13_FINAL_INDEPENDENT_AUDITS_PASS
