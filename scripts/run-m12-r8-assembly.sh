#!/bin/sh
set -eu
for arch in arm64 amd64;do
 for step in build-m12-installer build-m12-r8-payloads build-m12-r8-template finish-m12-final-live;do
  log=evidence/m12/$arch-r8-$step
  if sh "scripts/$step.sh" "$arch" > "$log.log" 2>&1;then echo 0 > "$log.exit";else c=$?;echo "$c" > "$log.exit";exit "$c";fi
 done
done
