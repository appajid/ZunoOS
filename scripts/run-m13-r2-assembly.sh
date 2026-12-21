#!/bin/bash
set -eu
E=evidence/m13-r2
until [ -f "$E/arm64-prepare.exit" ];do sleep 1;done
if [ "$(cat "$E/arm64-prepare.exit")" != 0 ];then
 mkdir "$E/inspection-path-pilot"
 mv "$E/arm64-prepare.exit" "$E/arm64-prepare.log" "$E/inspection-path-pilot/"
fi
for a in arm64 amd64;do
 if bash scripts/prepare-m13-r2b.sh "$a" > "$E/$a-prepare.log" 2>&1;then echo 0 > "$E/$a-prepare.exit";else code=$?;echo "$code" > "$E/$a-prepare.exit";exit "$code";fi
done
