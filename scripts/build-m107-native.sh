#!/bin/sh
set -eu
arch=$1;case "$arch" in arm64|amd64);;*)exit 64;;esac
repo=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
sdk=/var/tmp/zuno-compiler.m4-$arch
[ "$(cat "$sdk/zuno-m4-compiler.arch")" = "$arch" ]
rm -rf "$sdk/src-hardware-m107";cp -a "$repo/hardware-native" "$sdk/src-hardware-m107"
chroot "$sdk" sh /src-hardware-m107/build.sh /src-hardware-m107 /out-m107
mkdir -p "$repo/build/m10.7-$arch"
cp "$sdk/out-m107/zuno-settings" "$repo/build/m10.7-$arch/"
mkdir -p "$sdk/tests-m107"
cp "$repo/tests/m10/files.cpp" "$sdk/tests-m107/"
chroot "$sdk" sh -c 'c++ -std=c++20 -Os -Wall -Wextra -Werror -I/src-hardware-m107 /tests-m107/files.cpp /src-hardware-m107/desktop.cpp -o /out-m107/files-test $(pkg-config --cflags --libs cairo)'
chroot "$sdk" /out-m107/files-test
cp "$repo/tests/m10.2/search.cpp" "$sdk/tests-m107/search.cpp"
chroot "$sdk" sh -c 'c++ -std=c++20 -Os -Wall -Wextra -Werror -I/src-hardware-m107 /tests-m107/search.cpp /src-hardware-m107/desktop.cpp -o /out-m107/search-test $(pkg-config --cflags --libs cairo)'
chroot "$sdk" /out-m107/search-test
cp "$repo/tests/m10.3/appearance.cpp" "$sdk/tests-m107/appearance.cpp"
chroot "$sdk" sh -c 'c++ -std=c++20 -Os -Wall -Wextra -Werror -I/src-hardware-m107 /tests-m107/appearance.cpp /src-hardware-m107/desktop.cpp -o /out-m107/appearance-test $(pkg-config --cflags --libs cairo)'
chroot "$sdk" /out-m107/appearance-test
cp "$repo/tests/m10.4/recent.cpp" "$sdk/tests-m107/recent.cpp"
chroot "$sdk" sh -c 'c++ -std=c++20 -Os -Wall -Wextra -Werror -I/src-hardware-m107 /tests-m107/recent.cpp /src-hardware-m107/desktop.cpp -o /out-m107/recent-test $(pkg-config --cflags --libs cairo)'
chroot "$sdk" /out-m107/recent-test
cp "$repo/tests/m10.5/quick.cpp" "$sdk/tests-m107/quick.cpp"
chroot "$sdk" sh -c 'c++ -std=c++20 -Os -Wall -Wextra -Werror -I/src-hardware-m107 /tests-m107/quick.cpp /src-hardware-m107/desktop.cpp -o /out-m107/quick-test $(pkg-config --cflags --libs cairo)'
chroot "$sdk" /out-m107/quick-test
cp "$repo/tests/m10.6/keyboard.cpp" "$sdk/tests-m107/keyboard.cpp"
chroot "$sdk" sh -c 'c++ -std=c++20 -Os -Wall -Wextra -Werror -I/src-hardware-m107 /tests-m107/keyboard.cpp /src-hardware-m107/desktop.cpp -o /out-m107/keyboard-test $(pkg-config --cflags --libs cairo)'
chroot "$sdk" /out-m107/keyboard-test
cp "$repo/tests/m10.7/panels.cpp" "$sdk/tests-m107/panels.cpp"
chroot "$sdk" sh -c 'c++ -std=c++20 -Os -Wall -Wextra -Werror -I/src-hardware-m107 /tests-m107/panels.cpp /src-hardware-m107/desktop.cpp -o /out-m107/panels-test $(pkg-config --cflags --libs cairo)'
chroot "$sdk" /out-m107/panels-test
