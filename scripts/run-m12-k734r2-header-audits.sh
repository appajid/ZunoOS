#!/bin/sh
set -eu
for arch in arm64 amd64;do
 while [ ! -f evidence/m12-k734r2/$arch-header-clone.ready ];do sleep 2;done
 if sh scripts/test-m12-k734r2-header-recovery.sh "$arch" > evidence/m12-k734r2/$arch-header-recovery.log 2>&1;then echo 0 > evidence/m12-k734r2/$arch-header-recovery.exit;else c=$?;echo "$c" > evidence/m12-k734r2/$arch-header-recovery.exit;exit "$c";fi
done
