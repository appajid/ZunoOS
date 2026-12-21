#!/bin/sh
set -eu
arch=$1;case "$arch" in arm64|amd64);;*)exit 64;;esac
repo=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
sdk=/var/tmp/zuno-compiler.m4-$arch
[ "$(cat "$sdk/zuno-m4-compiler.arch")" = "$arch" ]
[ ! -e "$sdk/src-hardware-m110-complete" ];cp -a "$repo/hardware-native" "$sdk/src-hardware-m110-complete"
chroot "$sdk" sh /src-hardware-m110-complete/build.sh /src-hardware-m110-complete /out-m110-complete
mkdir -p "$repo/build/m10.10-final-$arch"
cp "$sdk/out-m110-complete/zuno-settings" "$repo/build/m10.10-final-$arch/"
mkdir -p "$sdk/tests-m110-complete"
cp "$repo/tests/m10/files.cpp" "$sdk/tests-m110-complete/"
chroot "$sdk" sh -c 'c++ -std=c++20 -Os -Wall -Wextra -Werror -I/src-hardware-m110-complete /tests-m110-complete/files.cpp /src-hardware-m110-complete/desktop.cpp -o /out-m110-complete/files-test $(pkg-config --cflags --libs cairo)'
chroot "$sdk" /out-m110-complete/files-test
cp "$repo/tests/m10.2/search.cpp" "$sdk/tests-m110-complete/search.cpp"
chroot "$sdk" sh -c 'c++ -std=c++20 -Os -Wall -Wextra -Werror -I/src-hardware-m110-complete /tests-m110-complete/search.cpp /src-hardware-m110-complete/desktop.cpp -o /out-m110-complete/search-test $(pkg-config --cflags --libs cairo)'
chroot "$sdk" /out-m110-complete/search-test
cp "$repo/tests/m10.3/appearance.cpp" "$sdk/tests-m110-complete/appearance.cpp"
chroot "$sdk" sh -c 'c++ -std=c++20 -Os -Wall -Wextra -Werror -I/src-hardware-m110-complete /tests-m110-complete/appearance.cpp /src-hardware-m110-complete/desktop.cpp -o /out-m110-complete/appearance-test $(pkg-config --cflags --libs cairo)'
chroot "$sdk" /out-m110-complete/appearance-test
cp "$repo/tests/m10.4/recent.cpp" "$sdk/tests-m110-complete/recent.cpp"
chroot "$sdk" sh -c 'c++ -std=c++20 -Os -Wall -Wextra -Werror -I/src-hardware-m110-complete /tests-m110-complete/recent.cpp /src-hardware-m110-complete/desktop.cpp -o /out-m110-complete/recent-test $(pkg-config --cflags --libs cairo)'
chroot "$sdk" /out-m110-complete/recent-test
cp "$repo/tests/m10.5/quick.cpp" "$sdk/tests-m110-complete/quick.cpp"
chroot "$sdk" sh -c 'c++ -std=c++20 -Os -Wall -Wextra -Werror -I/src-hardware-m110-complete /tests-m110-complete/quick.cpp /src-hardware-m110-complete/desktop.cpp -o /out-m110-complete/quick-test $(pkg-config --cflags --libs cairo)'
chroot "$sdk" /out-m110-complete/quick-test
cp "$repo/tests/m10.6/keyboard.cpp" "$sdk/tests-m110-complete/keyboard.cpp"
chroot "$sdk" sh -c 'c++ -std=c++20 -Os -Wall -Wextra -Werror -I/src-hardware-m110-complete /tests-m110-complete/keyboard.cpp /src-hardware-m110-complete/desktop.cpp -o /out-m110-complete/keyboard-test $(pkg-config --cflags --libs cairo)'
chroot "$sdk" /out-m110-complete/keyboard-test
cp "$repo/tests/m10.7/panels.cpp" "$sdk/tests-m110-complete/panels.cpp"
chroot "$sdk" sh -c 'c++ -std=c++20 -Os -Wall -Wextra -Werror -I/src-hardware-m110-complete /tests-m110-complete/panels.cpp /src-hardware-m110-complete/desktop.cpp -o /out-m110-complete/panels-test $(pkg-config --cflags --libs cairo)'
chroot "$sdk" /out-m110-complete/panels-test
cp "$repo/tests/m10.8/trash.cpp" "$sdk/tests-m110-complete/trash.cpp"
chroot "$sdk" sh -c 'c++ -std=c++20 -Os -Wall -Wextra -Werror -I/src-hardware-m110-complete /tests-m110-complete/trash.cpp /src-hardware-m110-complete/desktop.cpp -o /out-m110-complete/trash-test $(pkg-config --cflags --libs cairo)'
chroot "$sdk" /out-m110-complete/trash-test
cp "$repo/tests/m10.10/compose.cpp" "$sdk/tests-m110-complete/compose.cpp"
chroot "$sdk" sh -c 'c++ -std=c++20 -Os -Wall -Wextra -Werror -I/src-hardware-m110-complete /tests-m110-complete/compose.cpp -o /out-m110-complete/compose-test $(pkg-config --cflags --libs xkbcommon)'
chroot "$sdk" /out-m110-complete/compose-test
cp "$repo/tests/m10.9/client.cpp" "$sdk/tests-m110-complete/notify-client.cpp"
chroot "$sdk" sh -c 'c++ -std=c++20 -Os -Wall -Wextra -Werror /tests-m110-complete/notify-client.cpp -o /out-m110-complete/m109-notify-test $(pkg-config --cflags --libs dbus-1); strip /out-m110-complete/m109-notify-test'
cp "$sdk/out-m110-complete/m109-notify-test" "$repo/build/m10.10-final-$arch/"

cp "$repo/tests/m10.10/typed.cpp" "$sdk/tests-m110-complete/typed.cpp"
chroot "$sdk" sh -c 'c++ -std=c++20 -Os -Wall -Wextra -Werror -I/src-hardware-m110-complete /tests-m110-complete/typed.cpp /src-hardware-m110-complete/desktop.cpp -o /out-m110-complete/typed-test $(pkg-config --cflags --libs cairo xkbcommon)'
chroot "$sdk" /out-m110-complete/typed-test
cp "$repo/build/m10.10-r5-$arch-bin/zuno-unlock" "$repo/build/m10.10-r3-$arch-bin/desktop-shell.so" "$repo/build/m10.10-final-$arch/"

cp "$sdk/out-m110-complete/libzuno-accessibility.so" "$repo/build/m10.10-final-$arch/"
cp "$repo/hardware-native/accessibility-broker.cpp" "$sdk/tests-m110-complete/"
chroot "$sdk" sh -c 'c++ -std=c++20 -Os -flto -Wl,-z,max-page-size=4096,-z,separate-code -Wall -Wextra -Werror /tests-m110-complete/accessibility-broker.cpp -o /out-m110-complete/zuno-accessibility-broker $(pkg-config --cflags --libs gio-2.0); strip /out-m110-complete/zuno-accessibility-broker'
cp "$sdk/out-m110-complete/zuno-accessibility-broker" "$repo/build/m10.10-final-$arch/"
