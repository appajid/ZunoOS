#!/bin/sh
set -eu
arch=$1;sdk=/var/tmp/zuno-compiler.m4-$arch
cp tests/m11/windows-panel.cpp "$sdk/tests-m11-native/"
chroot "$sdk" sh -c 'c++ -std=c++20 -Os -Wall -Wextra -Werror -I/src-hardware-m11-native /tests-m11-native/windows-panel.cpp /src-hardware-m11-native/desktop.cpp -o /out-m11-native/windows-panel-test $(pkg-config --cflags --libs cairo)'
chroot "$sdk" /out-m11-native/windows-panel-test
