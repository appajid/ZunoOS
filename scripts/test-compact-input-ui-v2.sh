#!/bin/bash
set -euo pipefail
a=$1;sdk=/var/tmp/zuno-compiler.m4-$a;src=src-m151-input-menu-v2;out=out-m151-input-menu-v2
cp tests/m151-input-menu/ui.cpp "$sdk/$src/ui.cpp"
chroot "$sdk" sh -c "c++ -std=c++20 -Os -Wall -Wextra -Werror -I/$src/hardware-native /$src/ui.cpp /$src/hardware-native/desktop.cpp -o /$out/ui-test \$(pkg-config --cflags --libs cairo libjpeg pangocairo dbus-1)"
chroot "$sdk" env TZ=Asia/Kolkata /$out/ui-test /$out
mkdir -p evidence/m15.1-input-menu-v1/$a
cp "$sdk/$out/"*.png evidence/m15.1-input-menu-v1/$a/
