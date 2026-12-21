#!/bin/bash
set -euo pipefail
cd /mnt/zuno
E=evidence/a2.2-r1
for a in arm64 amd64;do
 sdk=/var/tmp/zuno-compiler.m4-$a
 for n in dev proc sys;do mountpoint -q "$sdk/$n" || mount --bind /$n "$sdk/$n";done
 [ ! -e "$sdk/src-a22-r1" ];mkdir "$sdk/src-a22-r1" "$sdk/out-a22-r1"
 cp -a hardware-native auth/session controls app-runtime "$sdk/src-a22-r1/"
 chroot "$sdk" sh /src-a22-r1/hardware-native/build.sh /src-a22-r1/hardware-native /out-a22-r1
 flags='-std=c++20 -Os -Wall -Wextra -Werror -Wl,-z,max-page-size=4096,-z,separate-code,-z,relro,-z,now,-z,noexecstack'
 for tool in owner resources;do
  libs=;[ "$tool" != owner ] || libs=-lpam
  chroot "$sdk" sh -c "c++ $flags /src-a22-r1/session/$tool.cpp -o /out-a22-r1/session-$tool $libs"
  chroot "$sdk" strip /out-a22-r1/session-$tool
 done
 for package in controls app-runtime;do
  chroot "$sdk" sh -c "cd /src-a22-r1/$package && cargo test --offline --locked && cargo build --offline --release --locked"
 done
 mkdir -p build/a22-native-r1-$a
 cp "$sdk/out-a22-r1/"{zuno-settings,session-owner,session-resources} build/a22-native-r1-$a/
 cp "$sdk/src-a22-r1/controls/target/release/zuno-controls" "$sdk/src-a22-r1/app-runtime/target/release/zuno-app-runtime" build/a22-native-r1-$a/
 echo 0 > "$E/$a-native.exit"
done
echo A22_NATIVE_BUILDS_PASS
