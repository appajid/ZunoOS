#!/bin/bash
set -eu
for arch in arm64 amd64;do
 until [ -f evidence/m12/kernel734-$arch-package.exit ];do
  sleep 2
 done
 [ "$(cat evidence/m12/kernel734-$arch-package.exit)" = 0 ]
 for step in prepare-m12-k734r2-stage build-m12-k734r2-payloads build-m12-k734r2-template finish-m12-k734r2-live;do
  log=evidence/m12-k734r2/$arch-$step
  if bash "scripts/$step.sh" "$arch" > "$log.log" 2>&1;then echo 0 > "$log.exit";else c=$?;echo "$c" > "$log.exit";exit "$c";fi
 done
done
echo M12_K734_ASSEMBLY_PASS
