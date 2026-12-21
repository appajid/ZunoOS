#!/bin/bash
set -euo pipefail
a=$1;sdk=/var/tmp/zuno-compiler.m4-$a;src=src-m151-input-menu-v3;out=out-m151-input-menu-v3
[ ! -e "$sdk/$src" ];mkdir "$sdk/$src" "$sdk/$out"
cp -a hardware-native "$sdk/$src/"
chroot "$sdk" sh /$src/hardware-native/build.sh /$src/hardware-native /$out/product
printf 'COMPACT_INPUT_NATIVE_BUILD_PASS %s\n' "$a"
