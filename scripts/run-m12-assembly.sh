#!/bin/sh
set -eu
for arch in arm64 amd64;do
 for step in build-m12-installer prepare-m12-root build-m12-payloads build-m12-template finish-m12-live;do
  log=evidence/m12/$arch-$step
  if sh "scripts/$step.sh" "$arch" > "$log.log" 2>&1;then echo 0 > "$log.exit";else code=$?;echo "$code" > "$log.exit";exit "$code";fi
 done
done
