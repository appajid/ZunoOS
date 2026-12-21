#!/bin/bash
set -euo pipefail
E=evidence/m14.4-r2
for a in arm64 amd64;do
 if true;then
  if bash scripts/build-m144-r2-module.sh "$a" > "$E/$a-module-build.log" 2>&1;then echo 0 > "$E/$a-module-build.exit";else echo $? > "$E/$a-module-build.exit";exit 1;fi
  if bash scripts/prove-m144-r2-source.sh "$a" > "$E/$a-source-proof.log" 2>&1;then echo 0 > "$E/$a-source-proof.exit";else echo $? > "$E/$a-source-proof.exit";exit 1;fi
 fi
 if bash scripts/prepare-m144-r2-stage.sh "$a" > "$E/$a-prepare.log" 2>&1 && bash scripts/build-m144-r2-payloads.sh "$a" > "$E/$a-payloads.log" 2>&1;then echo 0 > "$E/$a-payloads-ready.exit";else echo $? > "$E/$a-payloads-ready.exit";exit 1;fi
done
