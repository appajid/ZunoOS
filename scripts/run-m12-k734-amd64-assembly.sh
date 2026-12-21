#!/bin/bash
set -eu
arch=amd64
until [ -f evidence/m12/kernel734-amd64-package.exit ];do sleep 2;done
[ "$(cat evidence/m12/kernel734-amd64-package.exit)" = 0 ]
# ARM is already tested against immutable backing bytes. Resume AMD only.
[ "$(cat evidence/m12-k734/arm64-finish-m12-k734-live.exit)" = 0 ]
for step in prepare-m12-k734-stage build-m12-k734-payloads build-m12-k734-template finish-m12-k734-live;do
 log=evidence/m12-k734/$arch-$step
 [ ! -e "$log.exit" ]
 if bash "scripts/$step.sh" "$arch" > "$log.log" 2>&1;then echo 0 > "$log.exit";else c=$?;echo "$c" > "$log.exit";exit "$c";fi
done
echo M12_K734_ASSEMBLY_BOTH_ARCHITECTURES_COMPLETE
