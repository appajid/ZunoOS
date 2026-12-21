#!/bin/sh
set -eu
arch=$1;case "$arch" in arm64|amd64);;*)exit 64;;esac
repo=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
sdk=/var/tmp/zuno-compiler.m4-$arch
[ "$(cat "$sdk/zuno-m4-compiler.arch")" = "$arch" ]
rm -rf "$sdk/src-hardware-m109";cp -a "$repo/hardware-native" "$sdk/src-hardware-m109"
chroot "$sdk" sh /src-hardware-m109/build.sh /src-hardware-m109 /out-m109
mkdir -p "$repo/build/m10.9-$arch"
cp "$sdk/out-m109/zuno-settings" "$repo/build/m10.9-$arch/"
mkdir -p "$sdk/tests-m109"
cp "$repo/tests/m10/files.cpp" "$sdk/tests-m109/"
chroot "$sdk" sh -c 'c++ -std=c++20 -Os -Wall -Wextra -Werror -I/src-hardware-m109 /tests-m109/files.cpp /src-hardware-m109/desktop.cpp -o /out-m109/files-test $(pkg-config --cflags --libs cairo)'
chroot "$sdk" /out-m109/files-test
cp "$repo/tests/m10.2/search.cpp" "$sdk/tests-m109/search.cpp"
chroot "$sdk" sh -c 'c++ -std=c++20 -Os -Wall -Wextra -Werror -I/src-hardware-m109 /tests-m109/search.cpp /src-hardware-m109/desktop.cpp -o /out-m109/search-test $(pkg-config --cflags --libs cairo)'
chroot "$sdk" /out-m109/search-test
cp "$repo/tests/m10.3/appearance.cpp" "$sdk/tests-m109/appearance.cpp"
chroot "$sdk" sh -c 'c++ -std=c++20 -Os -Wall -Wextra -Werror -I/src-hardware-m109 /tests-m109/appearance.cpp /src-hardware-m109/desktop.cpp -o /out-m109/appearance-test $(pkg-config --cflags --libs cairo)'
chroot "$sdk" /out-m109/appearance-test
cp "$repo/tests/m10.4/recent.cpp" "$sdk/tests-m109/recent.cpp"
chroot "$sdk" sh -c 'c++ -std=c++20 -Os -Wall -Wextra -Werror -I/src-hardware-m109 /tests-m109/recent.cpp /src-hardware-m109/desktop.cpp -o /out-m109/recent-test $(pkg-config --cflags --libs cairo)'
chroot "$sdk" /out-m109/recent-test
cp "$repo/tests/m10.5/quick.cpp" "$sdk/tests-m109/quick.cpp"
chroot "$sdk" sh -c 'c++ -std=c++20 -Os -Wall -Wextra -Werror -I/src-hardware-m109 /tests-m109/quick.cpp /src-hardware-m109/desktop.cpp -o /out-m109/quick-test $(pkg-config --cflags --libs cairo)'
chroot "$sdk" /out-m109/quick-test
cp "$repo/tests/m10.6/keyboard.cpp" "$sdk/tests-m109/keyboard.cpp"
chroot "$sdk" sh -c 'c++ -std=c++20 -Os -Wall -Wextra -Werror -I/src-hardware-m109 /tests-m109/keyboard.cpp /src-hardware-m109/desktop.cpp -o /out-m109/keyboard-test $(pkg-config --cflags --libs cairo)'
chroot "$sdk" /out-m109/keyboard-test
cp "$repo/tests/m10.7/panels.cpp" "$sdk/tests-m109/panels.cpp"
chroot "$sdk" sh -c 'c++ -std=c++20 -Os -Wall -Wextra -Werror -I/src-hardware-m109 /tests-m109/panels.cpp /src-hardware-m109/desktop.cpp -o /out-m109/panels-test $(pkg-config --cflags --libs cairo)'
chroot "$sdk" /out-m109/panels-test
cp "$repo/tests/m10.8/trash.cpp" "$sdk/tests-m109/trash.cpp"
chroot "$sdk" sh -c 'c++ -std=c++20 -Os -Wall -Wextra -Werror -I/src-hardware-m109 /tests-m109/trash.cpp /src-hardware-m109/desktop.cpp -o /out-m109/trash-test $(pkg-config --cflags --libs cairo)'
chroot "$sdk" /out-m109/trash-test
