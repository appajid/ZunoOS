#!/bin/bash
set -euo pipefail
a=$1;sdk=/var/tmp/zuno-compiler.m4-$a;src=src-m151-input-v2;out=out-m151-input-v2
[ ! -e "$sdk/$src" ];mkdir "$sdk/$src" "$sdk/$out"
cp -a hardware-native "$sdk/$src/";cp -a compositor/input "$sdk/$src/module"
chroot "$sdk" sh -c 'test "$(pkg-config --modversion libweston-14)" = 14.0.2'
flags=;[ "$a" != arm64 ] || flags='-Wl,-z,max-page-size=4096,-z,separate-code'
chroot "$sdk" sh -c "c++ -std=c++20 -Os -flto -fPIC -fvisibility=hidden -shared -Wall -Wextra -Werror $flags -I/$src/hardware-native /$src/module/keyboard.cpp -o /$out/keyboard.so \$(pkg-config --cflags --libs libweston-14 wayland-server xkbcommon)"
chroot "$sdk" strip /$out/keyboard.so
chroot "$sdk" sh /$src/hardware-native/build.sh /$src/hardware-native /$out/product
mkdir -p "$sdk/usr/share/fonts/truetype/zuno-indic" "$sdk/usr/share/zunoos/wallpapers" "$sdk/usr/share/zunoos/branding"
install -m444 assets/fonts/indic-v1/*.ttf "$sdk/usr/share/fonts/truetype/zuno-indic/"
install -m444 assets/wallpapers/library-v1/*.jpg "$sdk/usr/share/zunoos/wallpapers/"
chroot "$sdk" fc-cache -f
unsquashfs -cat build/m1410-r2-$a/root-v1.squashfs usr/share/zunoos/branding/symbol.png > "$sdk/usr/share/zunoos/branding/symbol.png"
echo INPUT_V1_NATIVE_BUILD_PASS "$a"
