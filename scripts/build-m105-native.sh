#!/bin/sh
set -eu
arch=$1;case "$arch" in arm64|amd64);;*)exit 64;;esac
repo=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
sdk=/var/tmp/zuno-compiler.m4-$arch
[ "$(cat "$sdk/zuno-m4-compiler.arch")" = "$arch" ]
rm -rf "$sdk/src-hardware-m105";cp -a "$repo/hardware-native" "$sdk/src-hardware-m105"
chroot "$sdk" sh /src-hardware-m105/build.sh /src-hardware-m105 /out-m105
mkdir -p "$repo/build/m10.5-$arch"
cp "$sdk/out-m105/zuno-settings" "$repo/build/m10.5-$arch/"
mkdir -p "$sdk/tests-m105"
cp "$repo/tests/m10/files.cpp" "$sdk/tests-m105/"
chroot "$sdk" sh -c 'c++ -std=c++20 -Os -Wall -Wextra -Werror -I/src-hardware-m105 /tests-m105/files.cpp /src-hardware-m105/desktop.cpp -o /out-m105/files-test $(pkg-config --cflags --libs cairo)'
chroot "$sdk" /out-m105/files-test
cp "$repo/tests/m10.2/search.cpp" "$sdk/tests-m105/search.cpp"
chroot "$sdk" sh -c 'c++ -std=c++20 -Os -Wall -Wextra -Werror -I/src-hardware-m105 /tests-m105/search.cpp /src-hardware-m105/desktop.cpp -o /out-m105/search-test $(pkg-config --cflags --libs cairo)'
chroot "$sdk" /out-m105/search-test
cp "$repo/tests/m10.3/appearance.cpp" "$sdk/tests-m105/appearance.cpp"
chroot "$sdk" sh -c 'c++ -std=c++20 -Os -Wall -Wextra -Werror -I/src-hardware-m105 /tests-m105/appearance.cpp /src-hardware-m105/desktop.cpp -o /out-m105/appearance-test $(pkg-config --cflags --libs cairo)'
chroot "$sdk" /out-m105/appearance-test
cp "$repo/tests/m10.4/recent.cpp" "$sdk/tests-m105/recent.cpp"
chroot "$sdk" sh -c 'c++ -std=c++20 -Os -Wall -Wextra -Werror -I/src-hardware-m105 /tests-m105/recent.cpp /src-hardware-m105/desktop.cpp -o /out-m105/recent-test $(pkg-config --cflags --libs cairo)'
chroot "$sdk" /out-m105/recent-test
cp "$repo/tests/m10.5/quick.cpp" "$sdk/tests-m105/quick.cpp"
chroot "$sdk" sh -c 'c++ -std=c++20 -Os -Wall -Wextra -Werror -I/src-hardware-m105 /tests-m105/quick.cpp /src-hardware-m105/desktop.cpp -o /out-m105/quick-test $(pkg-config --cflags --libs cairo)'
chroot "$sdk" /out-m105/quick-test
