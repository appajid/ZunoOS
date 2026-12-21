#!/bin/sh
set -eu
arch=$1;case "$arch" in arm64|amd64);;*)exit 64;;esac
repo=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
sdk=/var/tmp/zuno-compiler.m4-$arch
[ "$(cat "$sdk/zuno-m4-compiler.arch")" = "$arch" ]
[ ! -e "$sdk/src-hardware-m11-native" ];cp -a "$repo/hardware-native" "$sdk/src-hardware-m11-native"
chroot "$sdk" sh /src-hardware-m11-native/build.sh /src-hardware-m11-native /out-m11-native
mkdir -p "$repo/build/m11-native-bins-$arch"
cp "$sdk/out-m11-native/zuno-settings" "$repo/build/m11-native-bins-$arch/"
mkdir -p "$sdk/tests-m11-native"
cp "$repo/tests/m10/files.cpp" "$sdk/tests-m11-native/"
chroot "$sdk" sh -c 'c++ -std=c++20 -Os -Wall -Wextra -Werror -I/src-hardware-m11-native /tests-m11-native/files.cpp /src-hardware-m11-native/desktop.cpp -o /out-m11-native/files-test $(pkg-config --cflags --libs cairo)'
chroot "$sdk" /out-m11-native/files-test
cp "$repo/tests/m10.2/search.cpp" "$sdk/tests-m11-native/search.cpp"
chroot "$sdk" sh -c 'c++ -std=c++20 -Os -Wall -Wextra -Werror -I/src-hardware-m11-native /tests-m11-native/search.cpp /src-hardware-m11-native/desktop.cpp -o /out-m11-native/search-test $(pkg-config --cflags --libs cairo)'
chroot "$sdk" /out-m11-native/search-test
cp "$repo/tests/m10.3/appearance.cpp" "$sdk/tests-m11-native/appearance.cpp"
chroot "$sdk" sh -c 'c++ -std=c++20 -Os -Wall -Wextra -Werror -I/src-hardware-m11-native /tests-m11-native/appearance.cpp /src-hardware-m11-native/desktop.cpp -o /out-m11-native/appearance-test $(pkg-config --cflags --libs cairo)'
chroot "$sdk" /out-m11-native/appearance-test
cp "$repo/tests/m10.4/recent.cpp" "$sdk/tests-m11-native/recent.cpp"
chroot "$sdk" sh -c 'c++ -std=c++20 -Os -Wall -Wextra -Werror -I/src-hardware-m11-native /tests-m11-native/recent.cpp /src-hardware-m11-native/desktop.cpp -o /out-m11-native/recent-test $(pkg-config --cflags --libs cairo)'
chroot "$sdk" /out-m11-native/recent-test
cp "$repo/tests/m10.5/quick.cpp" "$sdk/tests-m11-native/quick.cpp"
chroot "$sdk" sh -c 'c++ -std=c++20 -Os -Wall -Wextra -Werror -I/src-hardware-m11-native /tests-m11-native/quick.cpp /src-hardware-m11-native/desktop.cpp -o /out-m11-native/quick-test $(pkg-config --cflags --libs cairo)'
chroot "$sdk" /out-m11-native/quick-test
cp "$repo/tests/m10.6/keyboard.cpp" "$sdk/tests-m11-native/keyboard.cpp"
chroot "$sdk" sh -c 'c++ -std=c++20 -Os -Wall -Wextra -Werror -I/src-hardware-m11-native /tests-m11-native/keyboard.cpp /src-hardware-m11-native/desktop.cpp -o /out-m11-native/keyboard-test $(pkg-config --cflags --libs cairo)'
chroot "$sdk" /out-m11-native/keyboard-test
cp "$repo/tests/m10.7/panels.cpp" "$sdk/tests-m11-native/panels.cpp"
chroot "$sdk" sh -c 'c++ -std=c++20 -Os -Wall -Wextra -Werror -I/src-hardware-m11-native /tests-m11-native/panels.cpp /src-hardware-m11-native/desktop.cpp -o /out-m11-native/panels-test $(pkg-config --cflags --libs cairo)'
chroot "$sdk" /out-m11-native/panels-test
cp "$repo/tests/m10.8/trash.cpp" "$sdk/tests-m11-native/trash.cpp"
chroot "$sdk" sh -c 'c++ -std=c++20 -Os -Wall -Wextra -Werror -I/src-hardware-m11-native /tests-m11-native/trash.cpp /src-hardware-m11-native/desktop.cpp -o /out-m11-native/trash-test $(pkg-config --cflags --libs cairo)'
chroot "$sdk" /out-m11-native/trash-test
cp "$repo/tests/m10.10/compose.cpp" "$sdk/tests-m11-native/compose.cpp"
chroot "$sdk" sh -c 'c++ -std=c++20 -Os -Wall -Wextra -Werror -I/src-hardware-m11-native /tests-m11-native/compose.cpp -o /out-m11-native/compose-test $(pkg-config --cflags --libs xkbcommon)'
chroot "$sdk" /out-m11-native/compose-test
cp "$repo/tests/m10.9/client.cpp" "$sdk/tests-m11-native/notify-client.cpp"
chroot "$sdk" sh -c 'c++ -std=c++20 -Os -Wall -Wextra -Werror /tests-m11-native/notify-client.cpp -o /out-m11-native/m109-notify-test $(pkg-config --cflags --libs dbus-1); strip /out-m11-native/m109-notify-test'
cp "$sdk/out-m11-native/m109-notify-test" "$repo/build/m11-native-bins-$arch/"

cp "$repo/tests/m10.10/typed.cpp" "$sdk/tests-m11-native/typed.cpp"
chroot "$sdk" sh -c 'c++ -std=c++20 -Os -Wall -Wextra -Werror -I/src-hardware-m11-native /tests-m11-native/typed.cpp /src-hardware-m11-native/desktop.cpp -o /out-m11-native/typed-test $(pkg-config --cflags --libs cairo xkbcommon)'
chroot "$sdk" /out-m11-native/typed-test
cp "$repo/build/m10.10-r5-$arch-bin/zuno-unlock" "$repo/build/m10.10-r3-$arch-bin/desktop-shell.so" "$repo/build/m11-native-bins-$arch/"

cp "$sdk/out-m11-native/libzuno-accessibility.so" "$repo/build/m11-native-bins-$arch/"
cp "$repo/hardware-native/accessibility-broker.cpp" "$sdk/tests-m11-native/"
chroot "$sdk" sh -c 'c++ -std=c++20 -Os -flto -Wl,-z,max-page-size=4096,-z,separate-code -Wall -Wextra -Werror /tests-m11-native/accessibility-broker.cpp -o /out-m11-native/zuno-accessibility-broker $(pkg-config --cflags --libs gio-2.0); strip /out-m11-native/zuno-accessibility-broker'
cp "$sdk/out-m11-native/zuno-accessibility-broker" "$repo/build/m11-native-bins-$arch/"
