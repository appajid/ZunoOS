#!/bin/sh
set -eu
arch=$1;sdk=/var/tmp/zuno-compiler.m4-$arch;repo=$(pwd)
cp "$repo/build/m10.10-r5-$arch-bin/zuno-unlock" "$repo/build/m10.10-r3-$arch-bin/desktop-shell.so" "$repo/build/m10.10-final-$arch/"

cp "$sdk/out-m110-closure/libzuno-accessibility.so" "$repo/build/m10.10-final-$arch/"
cp "$repo/hardware-native/accessibility-broker.cpp" "$sdk/tests-m110-closure/"
chroot "$sdk" sh -c 'c++ -std=c++20 -Os -flto -Wl,-z,max-page-size=4096,-z,separate-code -Wall -Wextra -Werror /tests-m110-closure/accessibility-broker.cpp -o /out-m110-closure/zuno-accessibility-broker $(pkg-config --cflags --libs gio-2.0); strip /out-m110-closure/zuno-accessibility-broker'
cp "$sdk/out-m110-closure/zuno-accessibility-broker" "$repo/build/m10.10-final-$arch/"
