#!/bin/bash
set -euo pipefail
E=evidence/m14.9-r1
until [ -f "$E/input-clones.json" ];do sleep 3;done
for a in arm64 amd64;do
 bash scripts/prepare-m149-r1.sh "$a" > "$E/$a-prepare.log" 2>&1
 until [ -f "$E/$a-runtime.exit" ];do sleep 3;done
 [ "$(cat "$E/$a-runtime.exit")" = 0 ]
done
