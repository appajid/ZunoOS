#!/bin/sh
set -eu
arch=$1;case "$arch" in arm64|amd64);;*)exit 64;;esac
repo=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
sdk=/var/tmp/zuno-compiler.m4-$arch
[ "$(cat "$sdk/zuno-m4-compiler.arch")" = "$arch" ]
[ ! -e "$sdk/src-hardware-m110-closure" ];cp -a "$repo/hardware-native" "$sdk/src-hardware-m110-closure"
chroot "$sdk" sh /src-hardware-m110-closure/build.sh /src-hardware-m110-closure /out-m110-closure
mkdir -p "$repo/build/m10.10-final-$arch"
cp "$sdk/out-m110-closure/zuno-settings" "$repo/build/m10.10-final-$arch/"
mkdir -p "$sdk/tests-m110-closure"
cp "$repo/tests/m10/files.cpp" "$sdk/tests-m110-closure/"
chroot "$sdk" sh -c 'c++ -std=c++20 -Os -Wall -Wextra -Werror -I/src-hardware-m110-closure /tests-m110-closure/files.cpp /src-hardware-m110-closure/desktop.cpp -o /out-m110-closure/files-test $(pkg-config --cflags --libs cairo)'
chroot "$sdk" /out-m110-closure/files-test
cp "$repo/tests/m10.2/search.cpp" "$sdk/tests-m110-closure/search.cpp"
chroot "$sdk" sh -c 'c++ -std=c++20 -Os -Wall -Wextra -Werror -I/src-hardware-m110-closure /tests-m110-closure/search.cpp /src-hardware-m110-closure/desktop.cpp -o /out-m110-closure/search-test $(pkg-config --cflags --libs cairo)'
chroot "$sdk" /out-m110-closure/search-test
cp "$repo/tests/m10.3/appearance.cpp" "$sdk/tests-m110-closure/appearance.cpp"
chroot "$sdk" sh -c 'c++ -std=c++20 -Os -Wall -Wextra -Werror -I/src-hardware-m110-closure /tests-m110-closure/appearance.cpp /src-hardware-m110-closure/desktop.cpp -o /out-m110-closure/appearance-test $(pkg-config --cflags --libs cairo)'
chroot "$sdk" /out-m110-closure/appearance-test
cp "$repo/tests/m10.4/recent.cpp" "$sdk/tests-m110-closure/recent.cpp"
chroot "$sdk" sh -c 'c++ -std=c++20 -Os -Wall -Wextra -Werror -I/src-hardware-m110-closure /tests-m110-closure/recent.cpp /src-hardware-m110-closure/desktop.cpp -o /out-m110-closure/recent-test $(pkg-config --cflags --libs cairo)'
chroot "$sdk" /out-m110-closure/recent-test
cp "$repo/tests/m10.5/quick.cpp" "$sdk/tests-m110-closure/quick.cpp"
chroot "$sdk" sh -c 'c++ -std=c++20 -Os -Wall -Wextra -Werror -I/src-hardware-m110-closure /tests-m110-closure/quick.cpp /src-hardware-m110-closure/desktop.cpp -o /out-m110-closure/quick-test $(pkg-config --cflags --libs cairo)'
chroot "$sdk" /out-m110-closure/quick-test
cp "$repo/tests/m10.6/keyboard.cpp" "$sdk/tests-m110-closure/keyboard.cpp"
chroot "$sdk" sh -c 'c++ -std=c++20 -Os -Wall -Wextra -Werror -I/src-hardware-m110-closure /tests-m110-closure/keyboard.cpp /src-hardware-m110-closure/desktop.cpp -o /out-m110-closure/keyboard-test $(pkg-config --cflags --libs cairo)'
chroot "$sdk" /out-m110-closure/keyboard-test
cp "$repo/tests/m10.7/panels.cpp" "$sdk/tests-m110-closure/panels.cpp"
chroot "$sdk" sh -c 'c++ -std=c++20 -Os -Wall -Wextra -Werror -I/src-hardware-m110-closure /tests-m110-closure/panels.cpp /src-hardware-m110-closure/desktop.cpp -o /out-m110-closure/panels-test $(pkg-config --cflags --libs cairo)'
chroot "$sdk" /out-m110-closure/panels-test
cp "$repo/tests/m10.8/trash.cpp" "$sdk/tests-m110-closure/trash.cpp"
chroot "$sdk" sh -c 'c++ -std=c++20 -Os -Wall -Wextra -Werror -I/src-hardware-m110-closure /tests-m110-closure/trash.cpp /src-hardware-m110-closure/desktop.cpp -o /out-m110-closure/trash-test $(pkg-config --cflags --libs cairo)'
chroot "$sdk" /out-m110-closure/trash-test
cp "$repo/tests/m10.10/compose.cpp" "$sdk/tests-m110-closure/compose.cpp"
chroot "$sdk" sh -c 'c++ -std=c++20 -Os -Wall -Wextra -Werror -I/src-hardware-m110-closure /tests-m110-closure/compose.cpp -o /out-m110-closure/compose-test $(pkg-config --cflags --libs xkbcommon)'
chroot "$sdk" /out-m110-closure/compose-test
cp "$repo/tests/m10.9/client.cpp" "$sdk/tests-m110-closure/notify-client.cpp"
chroot "$sdk" sh -c 'c++ -std=c++20 -Os -Wall -Wextra -Werror /tests-m110-closure/notify-client.cpp -o /out-m110-closure/m109-notify-test $(pkg-config --cflags --libs dbus-1); strip /out-m110-closure/m109-notify-test'
cp "$sdk/out-m110-closure/m109-notify-test" "$repo/build/m10.10-final-$arch/"

cp "$repo/tests/m10.10/typed.cpp" "$sdk/tests-m110-closure/typed.cpp"
chroot "$sdk" sh -c 'c++ -std=c++20 -Os -Wall -Wextra -Werror -I/src-hardware-m110-closure /tests-m110-closure/typed.cpp /src-hardware-m110-closure/desktop.cpp -o /out-m110-closure/typed-test $(pkg-config --cflags --libs cairo xkbcommon)'
chroot "$sdk" /out-m110-closure/typed-test
cp "$repo/build/m10.10-r5-$arch-bin/zuno-unlock" "$repo/build/m10.10-r3-$arch-bin/desktop-shell.so" "$repo/build/m10.10-final-$arch/"

cp "$sdk/out-m110-closure/libzuno-accessibility.so" "$repo/build/m10.10-final-$arch/"
cp "$repo/hardware-native/accessibility-broker.cpp" "$sdk/tests-m110-closure/"
chroot "$sdk" sh -c 'c++ -std=c++20 -Os -flto -Wl,-z,max-page-size=4096,-z,separate-code -Wall -Wextra -Werror /tests-m110-closure/accessibility-broker.cpp -o /out-m110-closure/zuno-accessibility-broker $(pkg-config --cflags --libs gio-2.0); strip /out-m110-closure/zuno-accessibility-broker'
cp "$sdk/out-m110-closure/zuno-accessibility-broker" "$repo/build/m10.10-final-$arch/"
