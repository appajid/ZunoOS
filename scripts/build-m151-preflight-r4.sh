#!/bin/bash
set -euo pipefail
a=$1
python3 scripts/attest-m151-profile-r3.py "$a"
sdk=/var/tmp/zuno-compiler.m4-$a
for n in dev proc sys;do mountpoint -q "$sdk/$n" || mount --bind /$n "$sdk/$n";done
src=src-m151-preflight-r4;out=out-m151-preflight-r4
[ ! -e "$sdk/$src" ];mkdir "$sdk/$src"
cp -a hardware-native "$sdk/$src/hardware-native";cp -a controls "$sdk/$src/controls";cp -a tests/m1410 "$sdk/$src/tests"
chroot "$sdk" sh /$src/hardware-native/build.sh /$src/hardware-native /$out
chroot "$sdk" sh -c "cd /$src/controls && cargo test --offline --locked && cargo build --release --offline --locked"
chroot "$sdk" sh -c "c++ -std=c++20 -Os -Wall -Wextra -Werror -I/$src/hardware-native /$src/tests/system.cpp /$src/hardware-native/desktop.cpp -o /$out/system-test \$(pkg-config --cflags --libs cairo)"
chroot "$sdk" /$out/system-test
chroot "$sdk" sh -c "c++ -std=c++20 -Os -Wall -Wextra -Werror -I/$src/hardware-native /$src/tests/report.cpp -o /$out/report-test"
chroot "$sdk" /$out/report-test
for spec in 'm10/files.cpp' 'm10.2/search.cpp' 'm10.3/appearance.cpp' 'm10.4/recent.cpp' 'm10.5/quick.cpp' 'm1410/keyboard.cpp' 'm10.7/panels.cpp' 'm10.8/trash.cpp';do
 name=${spec%/*};name=${name//./_};cp "tests/$spec" "$sdk/$src/tests/$name.cpp"
 chroot "$sdk" sh -c "c++ -std=c++20 -Os -Wall -Wextra -Werror -I/$src/hardware-native /$src/tests/$name.cpp /$src/hardware-native/desktop.cpp -o /$out/$name-test \$(pkg-config --cflags --libs cairo)"
 chroot "$sdk" /$out/$name-test
done
cp tests/m151/skin.cpp "$sdk/$src/tests/skin.cpp"
chroot "$sdk" sh -c "c++ -std=c++20 -Os -Wall -Wextra -Werror -I/$src/hardware-native /$src/tests/skin.cpp /$src/hardware-native/desktop.cpp -o /$out/skin-test \$(pkg-config --cflags --libs cairo)"
chroot "$sdk" /$out/skin-test
flags=;[ "$a" != arm64 ] || flags='-Wl,-z,max-page-size=4096,-z,separate-code'
chroot "$sdk" c++ -std=c++20 -Os -Wall -Wextra -Werror $flags -I/$src/hardware-native /$src/tests/controls-probe.cpp -o /$out/controls-probe
chroot "$sdk" strip /$out/controls-probe
mkdir -p build/m151-preflight-r4-$a
cp "$sdk/$out/zuno-settings" "$sdk/$out/controls-probe" build/m151-preflight-r4-$a/
cp "$sdk/$src/controls/target/release/zuno-controls" build/m151-preflight-r4-$a/
echo M1410_PREFLIGHT_PASS "$a"
