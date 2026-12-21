#!/bin/sh
set -eu
arch=$1;case "$arch" in arm64|amd64);;*)exit 64;;esac
repo=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
sdk=/var/tmp/zuno-compiler.m4-$arch
[ "$(cat "$sdk/zuno-m4-compiler.arch")" = "$arch" ]
rm -rf "$sdk/src-hardware-m110-r6";cp -a "$repo/hardware-native" "$sdk/src-hardware-m110-r6"
chroot "$sdk" sh /src-hardware-m110-r6/build.sh /src-hardware-m110-r6 /out-m110-r6
mkdir -p "$repo/build/m10.10-r6-$arch-bin"
cp "$sdk/out-m110-r6/zuno-settings" "$repo/build/m10.10-r6-$arch-bin/"
mkdir -p "$sdk/tests-m110-r6"
cp "$repo/tests/m10/files.cpp" "$sdk/tests-m110-r6/"
chroot "$sdk" sh -c 'c++ -std=c++20 -Os -Wall -Wextra -Werror -I/src-hardware-m110-r6 /tests-m110-r6/files.cpp /src-hardware-m110-r6/desktop.cpp -o /out-m110-r6/files-test $(pkg-config --cflags --libs cairo)'
chroot "$sdk" /out-m110-r6/files-test
cp "$repo/tests/m10.2/search.cpp" "$sdk/tests-m110-r6/search.cpp"
chroot "$sdk" sh -c 'c++ -std=c++20 -Os -Wall -Wextra -Werror -I/src-hardware-m110-r6 /tests-m110-r6/search.cpp /src-hardware-m110-r6/desktop.cpp -o /out-m110-r6/search-test $(pkg-config --cflags --libs cairo)'
chroot "$sdk" /out-m110-r6/search-test
cp "$repo/tests/m10.3/appearance.cpp" "$sdk/tests-m110-r6/appearance.cpp"
chroot "$sdk" sh -c 'c++ -std=c++20 -Os -Wall -Wextra -Werror -I/src-hardware-m110-r6 /tests-m110-r6/appearance.cpp /src-hardware-m110-r6/desktop.cpp -o /out-m110-r6/appearance-test $(pkg-config --cflags --libs cairo)'
chroot "$sdk" /out-m110-r6/appearance-test
cp "$repo/tests/m10.4/recent.cpp" "$sdk/tests-m110-r6/recent.cpp"
chroot "$sdk" sh -c 'c++ -std=c++20 -Os -Wall -Wextra -Werror -I/src-hardware-m110-r6 /tests-m110-r6/recent.cpp /src-hardware-m110-r6/desktop.cpp -o /out-m110-r6/recent-test $(pkg-config --cflags --libs cairo)'
chroot "$sdk" /out-m110-r6/recent-test
cp "$repo/tests/m10.5/quick.cpp" "$sdk/tests-m110-r6/quick.cpp"
chroot "$sdk" sh -c 'c++ -std=c++20 -Os -Wall -Wextra -Werror -I/src-hardware-m110-r6 /tests-m110-r6/quick.cpp /src-hardware-m110-r6/desktop.cpp -o /out-m110-r6/quick-test $(pkg-config --cflags --libs cairo)'
chroot "$sdk" /out-m110-r6/quick-test
cp "$repo/tests/m10.6/keyboard.cpp" "$sdk/tests-m110-r6/keyboard.cpp"
chroot "$sdk" sh -c 'c++ -std=c++20 -Os -Wall -Wextra -Werror -I/src-hardware-m110-r6 /tests-m110-r6/keyboard.cpp /src-hardware-m110-r6/desktop.cpp -o /out-m110-r6/keyboard-test $(pkg-config --cflags --libs cairo)'
chroot "$sdk" /out-m110-r6/keyboard-test
cp "$repo/tests/m10.7/panels.cpp" "$sdk/tests-m110-r6/panels.cpp"
chroot "$sdk" sh -c 'c++ -std=c++20 -Os -Wall -Wextra -Werror -I/src-hardware-m110-r6 /tests-m110-r6/panels.cpp /src-hardware-m110-r6/desktop.cpp -o /out-m110-r6/panels-test $(pkg-config --cflags --libs cairo)'
chroot "$sdk" /out-m110-r6/panels-test
cp "$repo/tests/m10.8/trash.cpp" "$sdk/tests-m110-r6/trash.cpp"
chroot "$sdk" sh -c 'c++ -std=c++20 -Os -Wall -Wextra -Werror -I/src-hardware-m110-r6 /tests-m110-r6/trash.cpp /src-hardware-m110-r6/desktop.cpp -o /out-m110-r6/trash-test $(pkg-config --cflags --libs cairo)'
chroot "$sdk" /out-m110-r6/trash-test
cp "$repo/tests/m10.10/compose.cpp" "$sdk/tests-m110-r6/compose.cpp"
chroot "$sdk" sh -c 'c++ -std=c++20 -Os -Wall -Wextra -Werror -I/src-hardware-m110-r6 /tests-m110-r6/compose.cpp -o /out-m110-r6/compose-test $(pkg-config --cflags --libs xkbcommon)'
chroot "$sdk" /out-m110-r6/compose-test
cp "$repo/tests/m10.9/client.cpp" "$sdk/tests-m110-r6/notify-client.cpp"
chroot "$sdk" sh -c 'c++ -std=c++20 -Os -Wall -Wextra -Werror /tests-m110-r6/notify-client.cpp -o /out-m110-r6/m109-notify-test $(pkg-config --cflags --libs dbus-1); strip /out-m110-r6/m109-notify-test'
cp "$sdk/out-m110-r6/m109-notify-test" "$repo/build/m10.10-r6-$arch-bin/"

cp "$repo/tests/m10.10/typed.cpp" "$sdk/tests-m110-r6/typed.cpp"
chroot "$sdk" sh -c 'c++ -std=c++20 -Os -Wall -Wextra -Werror -I/src-hardware-m110-r6 /tests-m110-r6/typed.cpp /src-hardware-m110-r6/desktop.cpp -o /out-m110-r6/typed-test $(pkg-config --cflags --libs cairo xkbcommon)'
chroot "$sdk" /out-m110-r6/typed-test
cp "$repo/build/m10.10-r5-$arch-bin/zuno-unlock" "$repo/build/m10.10-r3-$arch-bin/desktop-shell.so" "$repo/build/m10.10-r6-$arch-bin/"
