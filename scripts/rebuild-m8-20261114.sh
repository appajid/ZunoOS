#!/bin/bash
# New source-built replacements; never overwrite historical baseline paths.
set -euo pipefail
cd /mnt/zuno
bash scripts/prepare-rebuild-network.sh
[ -x /var/tmp/zuno-compiler.m4-amd64/usr/sbin/grub-install ]
for arch in arm64 amd64; do
  sh scripts/build-m8-diagnostic.sh compile "$arch"
  sh scripts/build-m10-native.sh "$arch"
  cmp "build/m8-$arch/zuno-settings" "build/m10-$arch/zuno-settings"
done
bash scripts/assemble-rebuilt-m8.sh
