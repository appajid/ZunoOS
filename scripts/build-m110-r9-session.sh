#!/bin/sh
set -eu
arch=$1;sdk=/var/tmp/zuno-compiler.m4-$arch
[ ! -e "$sdk/src-hardware-m110-r9" ]
cp -a hardware-native "$sdk/src-hardware-m110-r9"
# Desktop/input helpers are byte-identical to the R7 native assertion suites.
cmp hardware-native/desktop.cpp "$sdk/src-hardware-m110-r7/desktop.cpp"
chroot "$sdk" sh /src-hardware-m110-r9/build.sh /src-hardware-m110-r9 /out-m110-r9
out=build/m10.10-r9-$arch-bin;mkdir "$out"
cp "$sdk/out-m110-r9/zuno-settings" "$out/"
cp build/m10.10-r7-$arch-bin/zuno-unlock build/m10.10-r7-$arch-bin/desktop-shell.so build/m10.10-r7-$arch-bin/m109-notify-test "$out/"
echo M110_R9_SESSION_BUILT "$arch"
