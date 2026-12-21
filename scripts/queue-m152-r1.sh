#!/bin/bash
set -euo pipefail
E=evidence/m15.2-r1
until [ -f "$E/input-clones.json" ];do sleep 3;done
for a in arm64 amd64;do
 until [ -f "$E/$a-native.exit" ];do sleep 3;done
 [ "$(cat "$E/$a-native.exit")" = 0 ]
done
for a in arm64 amd64;do
 bash scripts/prepare-m152-root-r1.sh "$a" > "$E/$a-root-build.log" 2>&1
 until [ -f "$E/$a-runtime.exit" ];do sleep 3;done
 [ "$(cat "$E/$a-runtime.exit")" = 0 ]
done
echo 0 > "$E/build-queue.exit"
