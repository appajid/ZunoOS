#!/bin/sh
set -eu
arch=$1;case "$arch" in arm64|amd64);;*)exit 64;;esac
repo=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
sdk=/var/tmp/zuno-compiler.m4-$arch
[ "$(cat "$sdk/zuno-m4-compiler.arch")" = "$arch" ]
rm -rf "$sdk/src-hardware-m110";cp -a "$repo/hardware-native" "$sdk/src-hardware-m110"
chroot "$sdk" sh /src-hardware-m110/build.sh /src-hardware-m110 /out-m110
mkdir -p "$repo/build/m10.10-$arch"
cp "$sdk/out-m110/zuno-settings" "$repo/build/m10.10-$arch/"
mkdir -p "$sdk/tests-m110"
cp "$repo/tests/m10/files.cpp" "$sdk/tests-m110/"
chroot "$sdk" sh -c 'c++ -std=c++20 -Os -Wall -Wextra -Werror -I/src-hardware-m110 /tests-m110/files.cpp /src-hardware-m110/desktop.cpp -o /out-m110/files-test $(pkg-config --cflags --libs cairo)'
chroot "$sdk" /out-m110/files-test
cp "$repo/tests/m10.2/search.cpp" "$sdk/tests-m110/search.cpp"
chroot "$sdk" sh -c 'c++ -std=c++20 -Os -Wall -Wextra -Werror -I/src-hardware-m110 /tests-m110/search.cpp /src-hardware-m110/desktop.cpp -o /out-m110/search-test $(pkg-config --cflags --libs cairo)'
chroot "$sdk" /out-m110/search-test
cp "$repo/tests/m10.3/appearance.cpp" "$sdk/tests-m110/appearance.cpp"
chroot "$sdk" sh -c 'c++ -std=c++20 -Os -Wall -Wextra -Werror -I/src-hardware-m110 /tests-m110/appearance.cpp /src-hardware-m110/desktop.cpp -o /out-m110/appearance-test $(pkg-config --cflags --libs cairo)'
chroot "$sdk" /out-m110/appearance-test
cp "$repo/tests/m10.4/recent.cpp" "$sdk/tests-m110/recent.cpp"
chroot "$sdk" sh -c 'c++ -std=c++20 -Os -Wall -Wextra -Werror -I/src-hardware-m110 /tests-m110/recent.cpp /src-hardware-m110/desktop.cpp -o /out-m110/recent-test $(pkg-config --cflags --libs cairo)'
chroot "$sdk" /out-m110/recent-test
cp "$repo/tests/m10.5/quick.cpp" "$sdk/tests-m110/quick.cpp"
chroot "$sdk" sh -c 'c++ -std=c++20 -Os -Wall -Wextra -Werror -I/src-hardware-m110 /tests-m110/quick.cpp /src-hardware-m110/desktop.cpp -o /out-m110/quick-test $(pkg-config --cflags --libs cairo)'
chroot "$sdk" /out-m110/quick-test
cp "$repo/tests/m10.6/keyboard.cpp" "$sdk/tests-m110/keyboard.cpp"
chroot "$sdk" sh -c 'c++ -std=c++20 -Os -Wall -Wextra -Werror -I/src-hardware-m110 /tests-m110/keyboard.cpp /src-hardware-m110/desktop.cpp -o /out-m110/keyboard-test $(pkg-config --cflags --libs cairo)'
chroot "$sdk" /out-m110/keyboard-test
cp "$repo/tests/m10.7/panels.cpp" "$sdk/tests-m110/panels.cpp"
chroot "$sdk" sh -c 'c++ -std=c++20 -Os -Wall -Wextra -Werror -I/src-hardware-m110 /tests-m110/panels.cpp /src-hardware-m110/desktop.cpp -o /out-m110/panels-test $(pkg-config --cflags --libs cairo)'
chroot "$sdk" /out-m110/panels-test
cp "$repo/tests/m10.8/trash.cpp" "$sdk/tests-m110/trash.cpp"
chroot "$sdk" sh -c 'c++ -std=c++20 -Os -Wall -Wextra -Werror -I/src-hardware-m110 /tests-m110/trash.cpp /src-hardware-m110/desktop.cpp -o /out-m110/trash-test $(pkg-config --cflags --libs cairo)'
chroot "$sdk" /out-m110/trash-test
cp "$repo/tests/m10.10/compose.cpp" "$sdk/tests-m110/compose.cpp"
chroot "$sdk" sh -c 'c++ -std=c++20 -Os -Wall -Wextra -Werror -I/src-hardware-m110 /tests-m110/compose.cpp -o /out-m110/compose-test $(pkg-config --cflags --libs xkbcommon)'
chroot "$sdk" /out-m110/compose-test
cp "$repo/tests/m10.9/client.cpp" "$sdk/tests-m110/notify-client.cpp"
chroot "$sdk" sh -c 'c++ -std=c++20 -Os -Wall -Wextra -Werror /tests-m110/notify-client.cpp -o /out-m110/m109-notify-test $(pkg-config --cflags --libs dbus-1); strip /out-m110/m109-notify-test'
cp "$sdk/out-m110/m109-notify-test" "$repo/build/m10.10-$arch/"
