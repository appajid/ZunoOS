#!/bin/bash
set -eu
for item in arm64:m13-r7:gpu amd64:m13-r9:ram2;do
 IFS=: read -r a profile recipe <<< "$item"
 E=evidence/$profile
 until [ -f "$E/$a-runtime.exit" ];do sleep 5;done
 if sh scripts/audit-m13-$recipe-disk.sh "$a" > "$E/$a-disk-audit.log" 2>&1 && python3 scripts/audit-m13-$recipe-image.py "$a" >> "$E/$a-disk-audit.log" 2>&1;then echo 0 > "$E/$a-audit.exit";else c=$?;echo "$c" > "$E/$a-audit.exit";exit "$c";fi
done
echo M13_FINAL_INDEPENDENT_AUDITS_PASS
