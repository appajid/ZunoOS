#!/bin/bash
set -euo pipefail
E=evidence/m14.8-r1
for a in arm64 amd64;do
 bash scripts/build-m148-controls-probe-r2.sh "$a" > "$E/$a-controls-probe-build.log" 2>&1
 bash scripts/prepare-m148-r1-stage.sh "$a" > "$E/$a-prepare.log" 2>&1
 bash scripts/build-m148-r1-payloads.sh "$a" > "$E/$a-payloads.log" 2>&1
 python3 scripts/build-m148-r1-sidecar.py "$a" > "$E/$a-sidecar.log" 2>&1
 echo 0 > "$E/$a-payloads-ready.exit"
 bash scripts/prepare-m148-r1-cases.sh "$a" > "$E/$a-case-prepare.log" 2>&1
 until [ -f "$E/$a-runtime.exit" ];do sleep 5;done
 [ "$(cat "$E/$a-runtime.exit")" = 0 ]
done
