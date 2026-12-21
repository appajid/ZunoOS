#!/bin/sh
set -eu
arch=$1;sdk=/var/tmp/zuno-compiler.m4-$arch
[ ! -e "$sdk/src-hardware-m110-r3" ]
cp -a hardware-native "$sdk/src-hardware-m110-r3"
chroot "$sdk" sh /src-hardware-m110-r3/build.sh /src-hardware-m110-r3 /out-m110-r3
out=build/m10.10-r3-$arch-bin;mkdir "$out"
cp "$sdk/out-m110-r3/zuno-settings" "$out/"
cp build/m10.10-$arch/zuno-unlock build/m10.10-$arch/desktop-shell.so build/m10.10-$arch/m109-notify-test "$out/"
echo M110_R3_SESSION_BUILT "$arch"
