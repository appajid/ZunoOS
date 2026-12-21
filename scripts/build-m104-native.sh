#!/bin/sh
set -eu
arch=$1;case "$arch" in arm64|amd64);;*)exit 64;;esac
repo=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
sdk=/var/tmp/zuno-compiler.m4-$arch
[ "$(cat "$sdk/zuno-m4-compiler.arch")" = "$arch" ]
rm -rf "$sdk/src-hardware-m104";cp -a "$repo/hardware-native" "$sdk/src-hardware-m104"
chroot "$sdk" sh /src-hardware-m104/build.sh /src-hardware-m104 /out-m104
mkdir -p "$repo/build/m10.4-$arch"
cp "$sdk/out-m104/zuno-settings" "$repo/build/m10.4-$arch/"
mkdir -p "$sdk/tests-m104"
cp "$repo/tests/m10/files.cpp" "$sdk/tests-m104/"
chroot "$sdk" sh -c 'c++ -std=c++20 -Os -Wall -Wextra -Werror -I/src-hardware-m104 /tests-m104/files.cpp /src-hardware-m104/desktop.cpp -o /out-m104/files-test $(pkg-config --cflags --libs cairo)'
chroot "$sdk" /out-m104/files-test
cp "$repo/tests/m10.2/search.cpp" "$sdk/tests-m104/search.cpp"
chroot "$sdk" sh -c 'c++ -std=c++20 -Os -Wall -Wextra -Werror -I/src-hardware-m104 /tests-m104/search.cpp /src-hardware-m104/desktop.cpp -o /out-m104/search-test $(pkg-config --cflags --libs cairo)'
chroot "$sdk" /out-m104/search-test
cp "$repo/tests/m10.3/appearance.cpp" "$sdk/tests-m104/appearance.cpp"
chroot "$sdk" sh -c 'c++ -std=c++20 -Os -Wall -Wextra -Werror -I/src-hardware-m104 /tests-m104/appearance.cpp /src-hardware-m104/desktop.cpp -o /out-m104/appearance-test $(pkg-config --cflags --libs cairo)'
chroot "$sdk" /out-m104/appearance-test
cp "$repo/tests/m10.4/recent.cpp" "$sdk/tests-m104/recent.cpp"
chroot "$sdk" sh -c 'c++ -std=c++20 -Os -Wall -Wextra -Werror -I/src-hardware-m104 /tests-m104/recent.cpp /src-hardware-m104/desktop.cpp -o /out-m104/recent-test $(pkg-config --cflags --libs cairo)'
chroot "$sdk" /out-m104/recent-test
