#!/bin/bash
set -euo pipefail
E=evidence/m14.7-r5
for a in arm64 amd64;do
 sdk=/var/tmp/zuno-compiler.m4-$a
 for n in dev proc sys;do mountpoint -q "$sdk/$n" || mount --bind /$n "$sdk/$n";done
 if [ "$a" = amd64 ];then
 bash scripts/prepare-m147-r5-stage.sh "$a" > "$E/$a-prepare.log" 2>&1
 bash scripts/build-m147-r5-payloads.sh "$a" > "$E/$a-payloads.log" 2>&1
 python3 scripts/build-m147-r5-sidecar.py "$a" > "$E/$a-sidecar.log" 2>&1
 fi
 echo 0 > "$E/$a-payloads-ready.exit"
 bash scripts/prepare-m147-r5-cases.sh "$a" > "$E/$a-case-prepare.log" 2>&1
 until [ -f "$E/$a-runtime.exit" ];do sleep 5;done
 [ "$(cat "$E/$a-runtime.exit")" = 0 ]
done
