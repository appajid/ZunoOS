#!/bin/bash
set -euo pipefail
a=$1;rev=r9;sdk=/var/tmp/zuno-compiler.m4-$a;src=src-m151-preflight-$rev;out=out-m151-final-unit-r5
[ ! -e "$sdk/$out" ];mkdir "$sdk/$out";cp tests/m1410/pending.cpp "$sdk/$out/pending.cpp"
chroot "$sdk" sh -c "c++ -std=c++20 -Os -Wall -Wextra -Werror -I/$src/hardware-native /$out/pending.cpp /out-m151-preflight-r9/desktop-unit.o -o /$out/pending-test \$(pkg-config --cflags --libs cairo libjpeg pangocairo dbus-1)"
chroot "$sdk" /$out/pending-test
cp tests/m1410/write-failure.cpp "$sdk/$out/write-failure.cpp"
chroot "$sdk" sh -c "c++ -std=c++20 -Os -Wall -Wextra -Werror -I/$src/hardware-native /$out/write-failure.cpp -o /$out/write-failure-test"
chroot "$sdk" /$out/write-failure-test
echo 0 > evidence/m15.1-r6/$a-final-native.exit
