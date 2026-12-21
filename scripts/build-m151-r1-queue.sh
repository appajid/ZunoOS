#!/bin/bash
set -euo pipefail
E=evidence/m15.1-r1
until [ -f "$E/input-clones.json" ] && [ -f "$E/amd64-preflight-r2.exit" ];do sleep 3;done
[ "$(cat "$E/arm64-preflight-r2.exit")" = 0 ];[ "$(cat "$E/amd64-preflight-r2.exit")" = 0 ]
for a in arm64 amd64;do
 if [ ! -f "$E/$a-final-native.exit" ];then bash scripts/test-m151-final-native-r1.sh "$a" > "$E/$a-final-native.log" 2>&1;fi
 [ "$(cat "$E/$a-final-native.exit")" = 0 ]
 B=build/m151-preflight-r2-$a;[ "$a" != amd64 ] || B=build/m151-preflight-r2-$a
 install -m555 "$B/controls-probe" build/m151-r1-$a/controls-probe
 bash scripts/prepare-m151-r1-stage.sh "$a" > "$E/$a-prepare.log" 2>&1
 bash scripts/build-m151-r1-payloads.sh "$a" > "$E/$a-payloads.log" 2>&1
 python3 scripts/build-m151-r1-sidecar.py "$a" > "$E/$a-sidecar.log" 2>&1
 echo 0 > "$E/$a-payloads-ready.exit"
 bash scripts/prepare-m151-r1-cases.sh "$a" > "$E/$a-case-prepare.log" 2>&1
 until [ -f "$E/$a-runtime.exit" ];do sleep 5;done
 [ "$(cat "$E/$a-runtime.exit")" = 0 ]
done
