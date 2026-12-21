#!/bin/sh
set -eu
for arch in arm64 amd64;do
 until grep -q "K734_KERNEL_AND_MODULES_BUILT $arch" evidence/m12/kernel734-build.log;do
  if [ -e evidence/m12/kernel734-build.exit ] && [ "$(cat evidence/m12/kernel734-build.exit)" != 0 ];then exit 1;fi
  sleep 2
 done
 if bash scripts/package-k734-kernel.sh "$arch" > evidence/m12/kernel734-$arch-package.log 2>&1;then echo 0 > evidence/m12/kernel734-$arch-package.exit;else c=$?;echo "$c" > evidence/m12/kernel734-$arch-package.exit;exit "$c";fi
done
