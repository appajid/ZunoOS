#!/bin/sh
set -eu
arch=$1;case "$arch" in arm64|amd64);;*)exit 64;;esac
repo=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
sdk=/var/tmp/zuno-compiler.m4-$arch
[ "$(cat "$sdk/zuno-m4-compiler.arch")" = "$arch" ]
rm -rf "$sdk/src-hardware-m10";cp -a "$repo/hardware-native" "$sdk/src-hardware-m10"
chroot "$sdk" sh /src-hardware-m10/build.sh /src-hardware-m10 /out-m10
mkdir -p "$repo/build/m10-$arch"
cp "$sdk/out-m10/zuno-settings" "$repo/build/m10-$arch/"
mkdir -p "$sdk/tests-m10"
cp "$repo/tests/m10/files.cpp" "$sdk/tests-m10/"
chroot "$sdk" sh -c 'c++ -std=c++20 -Os -Wall -Wextra -Werror -I/src-hardware-m10 /tests-m10/files.cpp /src-hardware-m10/desktop.cpp -o /out-m10/files-test $(pkg-config --cflags --libs cairo)'
chroot "$sdk" /out-m10/files-test
