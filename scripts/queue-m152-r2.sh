#!/bin/bash
set -euo pipefail
E=evidence/m15.2-r1
until [ -f "$E/input-clones.json" ];do sleep 3;done
for a in arm64 amd64;do
 until [ -f "$E/$a-native.exit" ];do sleep 3;done
 [ "$(cat "$E/$a-native.exit")" = 0 ]
done
for a in arm64 amd64;do
 if [ ! -f "$E/$a-payload-ready.exit" ];then bash scripts/prepare-m152-root-r1.sh "$a" > "$E/$a-root-build.log" 2>&1;fi
 until [ -f "$E/$a-runtime-r2.exit" ];do sleep 3;done
 [ "$(cat "$E/$a-runtime-r2.exit")" = 0 ]
done
echo 0 > "$E/build-queue-r2.exit"
