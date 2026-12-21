#!/bin/bash
set -euo pipefail
E=evidence/m15.1-r6
until [ -f "$E/input-clones.json" ];do sleep 3;done
for a in arm64 amd64;do
 until [ -f "$E/$a-preflight-r9.exit" ];do sleep 3;done
 [ "$(cat "$E/$a-preflight-r9.exit")" = 0 ]
 if [ ! -f "$E/$a-payloads-ready.exit" ];then
 if [ ! -f "$E/$a-final-native.exit" ];then bash scripts/test-m151-final-native-r6r2.sh "$a" > "$E/$a-final-native-r3.log" 2>&1;fi
 [ "$(cat "$E/$a-final-native.exit")" = 0 ]
 B=build/m151-preflight-r9-$a;[ "$a" != amd64 ] || B=build/m151-preflight-r9-$a
 install -m555 "$B/controls-probe" build/m151-r6-$a/controls-probe
 bash scripts/prepare-m151-r6-stage.sh "$a" > "$E/$a-prepare.log" 2>&1
 bash scripts/build-m151-r6-payloads.sh "$a" > "$E/$a-payloads.log" 2>&1
 python3 scripts/build-m151-r6-sidecar.py "$a" > "$E/$a-sidecar.log" 2>&1
 echo 0 > "$E/$a-payloads-ready.exit"
 bash scripts/prepare-m151-r6-cases.sh "$a" > "$E/$a-case-prepare.log" 2>&1
 fi
 until [ -f "$E/$a-runtime-r2.exit" ];do sleep 5;done
 [ "$(cat "$E/$a-runtime-r2.exit")" = 0 ]
done
