#!/bin/sh
set -eu
for arch in arm64 amd64;do
 until [ -f evidence/m12-k734r2/$arch-finish-m12-k734r2-live.exit ];do sleep 2;done
 [ "$(cat evidence/m12-k734r2/$arch-finish-m12-k734r2-live.exit)" = 0 ]
 if sh scripts/audit-m12-k734r2-payload.sh "$arch" > evidence/m12-k734r2/$arch-payload-audit.log 2>&1;then echo 0 > evidence/m12-k734r2/$arch-payload-audit.exit;else c=$?;echo "$c" > evidence/m12-k734r2/$arch-payload-audit.exit;exit "$c";fi
done
