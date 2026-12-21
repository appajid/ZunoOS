#!/bin/sh
set -eu
arch=$1;case "$arch" in arm64|amd64);;*)exit 64;;esac
repo=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
sdk=/var/tmp/zuno-compiler.m4-$arch
[ "$(cat "$sdk/zuno-m4-compiler.arch")" = "$arch" ]
rm -rf "$sdk/src-hardware-m108";cp -a "$repo/hardware-native" "$sdk/src-hardware-m108"
chroot "$sdk" sh /src-hardware-m108/build.sh /src-hardware-m108 /out-m108
mkdir -p "$repo/build/m10.8-$arch"
cp "$sdk/out-m108/zuno-settings" "$repo/build/m10.8-$arch/"
mkdir -p "$sdk/tests-m108"
cp "$repo/tests/m10/files.cpp" "$sdk/tests-m108/"
chroot "$sdk" sh -c 'c++ -std=c++20 -Os -Wall -Wextra -Werror -I/src-hardware-m108 /tests-m108/files.cpp /src-hardware-m108/desktop.cpp -o /out-m108/files-test $(pkg-config --cflags --libs cairo)'
chroot "$sdk" /out-m108/files-test
cp "$repo/tests/m10.2/search.cpp" "$sdk/tests-m108/search.cpp"
chroot "$sdk" sh -c 'c++ -std=c++20 -Os -Wall -Wextra -Werror -I/src-hardware-m108 /tests-m108/search.cpp /src-hardware-m108/desktop.cpp -o /out-m108/search-test $(pkg-config --cflags --libs cairo)'
chroot "$sdk" /out-m108/search-test
cp "$repo/tests/m10.3/appearance.cpp" "$sdk/tests-m108/appearance.cpp"
chroot "$sdk" sh -c 'c++ -std=c++20 -Os -Wall -Wextra -Werror -I/src-hardware-m108 /tests-m108/appearance.cpp /src-hardware-m108/desktop.cpp -o /out-m108/appearance-test $(pkg-config --cflags --libs cairo)'
chroot "$sdk" /out-m108/appearance-test
cp "$repo/tests/m10.4/recent.cpp" "$sdk/tests-m108/recent.cpp"
chroot "$sdk" sh -c 'c++ -std=c++20 -Os -Wall -Wextra -Werror -I/src-hardware-m108 /tests-m108/recent.cpp /src-hardware-m108/desktop.cpp -o /out-m108/recent-test $(pkg-config --cflags --libs cairo)'
chroot "$sdk" /out-m108/recent-test
cp "$repo/tests/m10.5/quick.cpp" "$sdk/tests-m108/quick.cpp"
chroot "$sdk" sh -c 'c++ -std=c++20 -Os -Wall -Wextra -Werror -I/src-hardware-m108 /tests-m108/quick.cpp /src-hardware-m108/desktop.cpp -o /out-m108/quick-test $(pkg-config --cflags --libs cairo)'
chroot "$sdk" /out-m108/quick-test
cp "$repo/tests/m10.6/keyboard.cpp" "$sdk/tests-m108/keyboard.cpp"
chroot "$sdk" sh -c 'c++ -std=c++20 -Os -Wall -Wextra -Werror -I/src-hardware-m108 /tests-m108/keyboard.cpp /src-hardware-m108/desktop.cpp -o /out-m108/keyboard-test $(pkg-config --cflags --libs cairo)'
chroot "$sdk" /out-m108/keyboard-test
cp "$repo/tests/m10.7/panels.cpp" "$sdk/tests-m108/panels.cpp"
chroot "$sdk" sh -c 'c++ -std=c++20 -Os -Wall -Wextra -Werror -I/src-hardware-m108 /tests-m108/panels.cpp /src-hardware-m108/desktop.cpp -o /out-m108/panels-test $(pkg-config --cflags --libs cairo)'
chroot "$sdk" /out-m108/panels-test
cp "$repo/tests/m10.8/trash.cpp" "$sdk/tests-m108/trash.cpp"
chroot "$sdk" sh -c 'c++ -std=c++20 -Os -Wall -Wextra -Werror -I/src-hardware-m108 /tests-m108/trash.cpp /src-hardware-m108/desktop.cpp -o /out-m108/trash-test $(pkg-config --cflags --libs cairo)'
chroot "$sdk" /out-m108/trash-test
