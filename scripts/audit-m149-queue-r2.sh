#!/bin/bash
set -euo pipefail
E=evidence/m14.9-r1
for a in arm64 amd64;do until [ -f "$E/$a-runtime.exit" ];do sleep 3;done;[ "$(cat "$E/$a-runtime.exit")" = 0 ];done
for a in arm64 amd64;do for c in candidate fallback;do
 (bash scripts/audit-m149-disk-r2.sh "$a" "$c" && python3 scripts/audit-m149-r1-gpt.py "$a" "$c" && python3 scripts/audit-m149-r1-slots.py "$a" "$c") > "$E/$a-$c-audit-r2.log" 2>&1
 echo 0 > "$E/$a-$c-audit.exit"
done;done
echo 0 > "$E/all-audits.exit"
