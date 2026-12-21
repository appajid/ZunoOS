#!/bin/bash
set -euo pipefail
cd /mnt/zuno
bash scripts/prepare-rebuild-network.sh
[ -x /var/tmp/zuno-compiler.m4-amd64/usr/sbin/grub-install ]
for arch in arm64 amd64; do
 export ZUNO_ARCH=$arch ZUNO_WINDOWS=0
 [ "$arch" != amd64 ] || export ZUNO_WINDOWS=1
 sh scripts/build-m8-diagnostic.sh image "build/m6-verified-$arch" "build/desktop-diag7-rebuilt-20261114-$arch" /var/tmp/zuno-compiler.m4-amd64
done
printf 'REBUILD_BOTH_IMAGES_COMPLETE\n'
