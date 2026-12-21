#!/bin/sh
set -eu
arch=$1;case "$arch" in arm64|amd64);;*)exit 64;;esac
repo=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
sdk=/var/tmp/zuno-compiler.m4-$arch
[ "$(cat "$sdk/zuno-m4-compiler.arch")" = "$arch" ]
rm -rf "$sdk/src-hardware-m103";cp -a "$repo/hardware-native" "$sdk/src-hardware-m103"
chroot "$sdk" sh /src-hardware-m103/build.sh /src-hardware-m103 /out-m103
mkdir -p "$repo/build/m10.3-$arch"
cp "$sdk/out-m103/zuno-settings" "$repo/build/m10.3-$arch/"
mkdir -p "$sdk/tests-m103"
cp "$repo/tests/m10/files.cpp" "$sdk/tests-m103/"
chroot "$sdk" sh -c 'c++ -std=c++20 -Os -Wall -Wextra -Werror -I/src-hardware-m103 /tests-m103/files.cpp /src-hardware-m103/desktop.cpp -o /out-m103/files-test $(pkg-config --cflags --libs cairo)'
chroot "$sdk" /out-m103/files-test
cp "$repo/tests/m10.2/search.cpp" "$sdk/tests-m103/search.cpp"
chroot "$sdk" sh -c 'c++ -std=c++20 -Os -Wall -Wextra -Werror -I/src-hardware-m103 /tests-m103/search.cpp /src-hardware-m103/desktop.cpp -o /out-m103/search-test $(pkg-config --cflags --libs cairo)'
chroot "$sdk" /out-m103/search-test
cp "$repo/tests/m10.3/appearance.cpp" "$sdk/tests-m103/appearance.cpp"
chroot "$sdk" sh -c 'c++ -std=c++20 -Os -Wall -Wextra -Werror -I/src-hardware-m103 /tests-m103/appearance.cpp /src-hardware-m103/desktop.cpp -o /out-m103/appearance-test $(pkg-config --cflags --libs cairo)'
chroot "$sdk" /out-m103/appearance-test
