#!/bin/bash
set -eu
E=evidence/m13-r6
until [ -f "$E/amd64-runtime.exit" ];do sleep 5;done
if sh scripts/audit-m13-pm-disk.sh amd64 > "$E/amd64-disk-audit.log" 2>&1 && python3 scripts/audit-m13-pm-image.py amd64 >> "$E/amd64-disk-audit.log" 2>&1;then echo 0 > "$E/amd64-audit.exit";else c=$?;echo "$c" > "$E/amd64-audit.exit";exit "$c";fi
