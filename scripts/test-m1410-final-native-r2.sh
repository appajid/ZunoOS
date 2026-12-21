#!/bin/bash
set -euo pipefail
a=$1;rev=r1;[ "$a" != amd64 ] || rev=r2;sdk=/var/tmp/zuno-compiler.m4-$a;src=src-m1410-preflight-$rev;out=out-m1410-final-unit-r1
[ ! -e "$sdk/$out" ];mkdir "$sdk/$out";cp tests/m1410/pending.cpp "$sdk/$out/pending.cpp"
chroot "$sdk" sh -c "c++ -std=c++20 -Os -Wall -Wextra -Werror -I/$src/hardware-native /$out/pending.cpp /$src/hardware-native/desktop.cpp -o /$out/pending-test \$(pkg-config --cflags --libs cairo)"
chroot "$sdk" /$out/pending-test
cp tests/m1410/write-failure.cpp "$sdk/$out/write-failure.cpp"
chroot "$sdk" sh -c "c++ -std=c++20 -Os -Wall -Wextra -Werror -I/$src/hardware-native /$out/write-failure.cpp -o /$out/write-failure-test"
chroot "$sdk" /$out/write-failure-test
echo 0 > evidence/m14.10-r2/$a-final-native.exit
