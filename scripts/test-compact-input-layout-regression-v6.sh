#!/bin/bash
set -euo pipefail
a=$1;sdk=/var/tmp/zuno-compiler.m4-$a;src=src-m151-input-menu-v6;out=out-m151-input-menu-v6
cp tests/m151-input/layouts.cpp "$sdk/$src/layouts-test.cpp"
chroot "$sdk" sh -c "c++ -std=c++20 -Os -Wall -Wextra -Werror -I/$src/hardware-native /$src/layouts-test.cpp /$src/hardware-native/desktop.cpp -o /$out/layouts-test \$(pkg-config --cflags --libs cairo libjpeg pangocairo xkbcommon)"
chroot "$sdk" /$out/layouts-test /$out
mkdir -p evidence/m15.1-input-menu-v1/$a
cp "$sdk/$out/"*.png evidence/m15.1-input-menu-v1/$a/
