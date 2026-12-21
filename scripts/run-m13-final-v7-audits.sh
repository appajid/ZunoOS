#!/bin/bash
set -eu
for item in arm64:m13-r20:memory-budget amd64:m13-r20:memory-budget;do
 IFS=: read -r a profile kind <<< "$item";E=evidence/$profile
 until [ -f "$E/$a-runtime.exit" ];do sleep 5;done
 if sh scripts/audit-m13-$kind-disk.sh "$a" > "$E/$a-disk-audit.log" 2>&1 && python3 scripts/audit-m13-$kind-image.py "$a" >> "$E/$a-disk-audit.log" 2>&1;then echo 0 > "$E/$a-audit.exit";else c=$?;echo "$c" > "$E/$a-audit.exit";exit "$c";fi
done
echo M13_FINAL_INDEPENDENT_AUDITS_PASS
