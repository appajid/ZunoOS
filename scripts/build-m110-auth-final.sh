#!/bin/sh
set -eu
arch=$1;sdk=/var/tmp/zuno-compiler.m4-$arch
mkdir "$sdk/src-auth-m110-r5";cp auth/unlock.cpp "$sdk/src-auth-m110-r5/"
chroot "$sdk" sh -c 'link=;case "$(c++ -dumpmachine)" in aarch64*)link="-Wl,-z,max-page-size=4096,-z,separate-code";;esac;c++ -std=c++20 -Os $link -Wall -Wextra -Werror /src-auth-m110-r5/unlock.cpp -lpam -o /out-m110/zuno-unlock-r5;strip /out-m110/zuno-unlock-r5'
mkdir "build/m10.10-r5-$arch-bin";cp build/m10.10-r3-$arch-bin/zuno-settings build/m10.10-r3-$arch-bin/desktop-shell.so build/m10.10-r3-$arch-bin/m109-notify-test "build/m10.10-r5-$arch-bin/";cp "$sdk/out-m110/zuno-unlock-r5" "build/m10.10-r5-$arch-bin/zuno-unlock"
echo M110_AUTH_FINAL_BUILT "$arch"
