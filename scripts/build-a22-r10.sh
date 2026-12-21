#!/bin/bash
set -euo pipefail
cd /mnt/zuno
for a in arm64 amd64;do
 sdk=/var/tmp/zuno-compiler.m4-$a
 [ ! -e "$sdk/src-a22-r10" ];mkdir "$sdk/src-a22-r10" "$sdk/out-a22-r10"
 cp -a hardware-native auth/session controls desktop-runtime "$sdk/src-a22-r10/"
 for tool in owner resources;do
  libs=;[ "$tool" != owner ] || libs=-lpam
  chroot "$sdk" sh -c "c++ -std=c++20 -Os -Wall -Wextra -Werror -Wl,-z,max-page-size=4096,-z,separate-code,-z,relro,-z,now,-z,noexecstack /src-a22-r10/session/$tool.cpp -o /out-a22-r10/session-$tool $libs && strip /out-a22-r10/session-$tool"
 done
 d=build/a22-native-r10-$a;mkdir "$d"
 for n in zuno-settings zuno-controls zuno-app-runtime;do cp build/a22-native-r9-$a/$n "$d/$n";cmp build/a22-native-r9-$a/$n "$d/$n";done
 cp "$sdk/out-a22-r10/"{session-owner,session-resources} "$d/"
 chroot "$sdk" /out-a21-r6/lifetime-test
 echo 0 > "evidence/a2.2-r6/$a-native.exit"
done
echo A22_R9_NATIVE_PASS
