#!/bin/bash
set -eu
E=evidence/m13-r7
for a in arm64 amd64;do
 until [ -f "$E/$a-runtime.exit" ];do sleep 5;done
 if sh scripts/audit-m13-gpu-disk.sh "$a" > "$E/$a-disk-audit.log" 2>&1 && python3 scripts/audit-m13-gpu-image.py "$a" >> "$E/$a-disk-audit.log" 2>&1;then echo 0 > "$E/$a-audit.exit";else c=$?;echo "$c" > "$E/$a-audit.exit";exit "$c";fi
done
echo M13_INDEPENDENT_AUDITS_PASS
