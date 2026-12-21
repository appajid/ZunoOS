#!/bin/sh
set -eu
arch=$1;case "$arch" in arm64|amd64);;*)exit 64;;esac
repo=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
sdk=/var/tmp/zuno-compiler.m4-$arch
[ "$(cat "$sdk/zuno-m4-compiler.arch")" = "$arch" ]
rm -rf "$sdk/src-hardware-m102";cp -a "$repo/hardware-native" "$sdk/src-hardware-m102"
chroot "$sdk" sh /src-hardware-m102/build.sh /src-hardware-m102 /out-m102
mkdir -p "$repo/build/m10.2-$arch"
cp "$sdk/out-m102/zuno-settings" "$repo/build/m10.2-$arch/"
mkdir -p "$sdk/tests-m102"
cp "$repo/tests/m10/files.cpp" "$sdk/tests-m102/"
chroot "$sdk" sh -c 'c++ -std=c++20 -Os -Wall -Wextra -Werror -I/src-hardware-m102 /tests-m102/files.cpp /src-hardware-m102/desktop.cpp -o /out-m102/files-test $(pkg-config --cflags --libs cairo)'
chroot "$sdk" /out-m102/files-test
cp "$repo/tests/m10.2/search.cpp" "$sdk/tests-m102/search.cpp"
chroot "$sdk" sh -c 'c++ -std=c++20 -Os -Wall -Wextra -Werror -I/src-hardware-m102 /tests-m102/search.cpp /src-hardware-m102/desktop.cpp -o /out-m102/search-test $(pkg-config --cflags --libs cairo)'
chroot "$sdk" /out-m102/search-test
