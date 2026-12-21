#!/bin/bash
set -euo pipefail
a=$1;sdk=/var/tmp/zuno-compiler.m4-$a;out=out-m148-controls-r2
[ "$(cat evidence/m14.8-r1/$a-preflight.exit)" = 0 ]
[ ! -e "$sdk/$out" ];mkdir "$sdk/$out"
cp "$sdk/src-m148-preflight-r1/tests/controls-probe.cpp" evidence/m14.8-r1/$a-controls-probe-initial.cpp
cp tests/m148/controls-probe.cpp "$sdk/$out/source.cpp"
flags=;[ "$a" != arm64 ] || flags='-Wl,-z,max-page-size=4096,-z,separate-code'
chroot "$sdk" c++ -std=c++20 -Os -Wall -Wextra -Werror $flags -I/src-m148-preflight-r1/hardware-native /$out/source.cpp -o /$out/controls-probe
chroot "$sdk" strip /$out/controls-probe
cp "$sdk/$out/controls-probe" build/m148-r1-$a/controls-probe
cp tests/m148/system.cpp "$sdk/$out/system.cpp"
chroot "$sdk" sh -c "c++ -std=c++20 -Os -Wall -Wextra -Werror -I/src-m148-preflight-r1/hardware-native /$out/system.cpp /src-m148-preflight-r1/hardware-native/desktop.cpp -o /$out/system-test \$(pkg-config --cflags --libs cairo)"
chroot "$sdk" /$out/system-test
echo M148_FINAL_NATIVE_TESTS_PASS "$a"
