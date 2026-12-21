#!/bin/sh
set -eu
E=evidence/m12-k734r2
for a in arm64 amd64;do
 name=signature-rejected
 until [ -f "$E/$a-$name.json" ];do sleep 2;done
 if sh scripts/audit-m12-k734r2-disk.sh "$a" "$name" > "$E/$a-$name-state-audit.log" 2>&1 && python3 scripts/audit-m12-k734r2-slots.py "$a" "$name" >> "$E/$a-$name-state-audit.log" 2>&1 && python3 scripts/audit-m12-k734r2-gpt.py "$a" "$name" >> "$E/$a-$name-state-audit.log" 2>&1;then echo 0 > "$E/$a-$name-state-audit.exit";else c=$?;echo "$c" > "$E/$a-$name-state-audit.exit";exit "$c";fi
done
echo M12_SIGNATURE_INDEPENDENT_AUDITS_PASS
