#!/bin/bash
set -euo pipefail
a=$1
python3 scripts/attest-m151-profile-r5.py "$a"
sdk=/var/tmp/zuno-compiler.m4-$a
for n in dev proc sys;do mountpoint -q "$sdk/$n" || mount --bind /$n "$sdk/$n";done
src=src-m151-preflight-r8;out=out-m151-preflight-r8
[ ! -e "$sdk/$src" ];mkdir "$sdk/$src"
cp -a hardware-native "$sdk/$src/hardware-native";cp -a controls "$sdk/$src/controls";cp -a tests/m1410 "$sdk/$src/tests"
cp tests/m151/system.cpp "$sdk/$src/tests/system.cpp"
mkdir -p "$sdk/usr/share/zunoos/branding" "$sdk/usr/share/zunoos/wallpapers"
install -m444 assets/wallpapers/library-v1/*.jpg "$sdk/usr/share/zunoos/wallpapers/"
install -m444 assets/wallpapers/zuno-waves-1280.png "$sdk/usr/share/zunoos/branding/wallpaper.png"
chroot "$sdk" sh /$src/hardware-native/build.sh /$src/hardware-native /$out
chroot "$sdk" sh -c "cd /$src/controls && cargo test --offline --locked && cargo build --release --offline --locked"
chroot "$sdk" sh -c "c++ -std=c++20 -Os -Wall -Wextra -Werror -I/$src/hardware-native /$src/tests/system.cpp /$src/hardware-native/desktop.cpp -o /$out/system-test \$(pkg-config --cflags --libs cairo libjpeg pangocairo dbus-1)"
chroot "$sdk" /$out/system-test
chroot "$sdk" sh -c "c++ -std=c++20 -Os -Wall -Wextra -Werror -I/$src/hardware-native /$src/tests/report.cpp -o /$out/report-test"
chroot "$sdk" /$out/report-test
for spec in 'm151-final-r5/files-r2.cpp' 'm10.2/search.cpp' 'm151/appearance.cpp' 'm151/recent.cpp' 'm151/quick.cpp' 'm151/keyboard.cpp' 'm10.7/panels.cpp' 'm10.8/trash.cpp';do
 name=${spec//\//_};name=${name//./_};name=${name%_cpp};cp "tests/$spec" "$sdk/$src/tests/$name.cpp"
 chroot "$sdk" sh -c "c++ -std=c++20 -Os -Wall -Wextra -Werror -I/$src/hardware-native /$src/tests/$name.cpp /$src/hardware-native/desktop.cpp -o /$out/$name-test \$(pkg-config --cflags --libs cairo libjpeg pangocairo dbus-1)"
 chroot "$sdk" /$out/$name-test
done
cp tests/m151-final-r5/skin.cpp "$sdk/$src/tests/skin.cpp"
chroot "$sdk" sh -c "c++ -std=c++20 -Os -Wall -Wextra -Werror -I/$src/hardware-native /$src/tests/skin.cpp /$src/hardware-native/desktop.cpp -o /$out/skin-test \$(pkg-config --cflags --libs cairo libjpeg pangocairo dbus-1)"
chroot "$sdk" /$out/skin-test
cp tests/m151/notifications.cpp "$sdk/$src/tests/skin-notifications.cpp"
chroot "$sdk" sh -c "c++ -std=c++20 -Os -Wall -Wextra -Werror -I/$src/hardware-native /$src/tests/skin-notifications.cpp /$src/hardware-native/notifications.cpp /$src/hardware-native/desktop.cpp -o /$out/skin-notifications-test \$(pkg-config --cflags --libs cairo dbus-1 libjpeg pangocairo)"
chroot "$sdk" /$out/skin-notifications-test
for test in clock-menu wallpapers;do
 cp "tests/m151/$test.cpp" "$sdk/$src/tests/$test.cpp"
 chroot "$sdk" sh -c "c++ -std=c++20 -Os -Wall -Wextra -Werror -I/$src/hardware-native /$src/tests/$test.cpp /$src/hardware-native/desktop.cpp -o /$out/$test-test \$(pkg-config --cflags --libs cairo libjpeg pangocairo dbus-1)"
 chroot "$sdk" /$out/$test-test /$out
done
flags=;[ "$a" != arm64 ] || flags='-Wl,-z,max-page-size=4096,-z,separate-code'
chroot "$sdk" c++ -std=c++20 -Os -Wall -Wextra -Werror $flags -I/$src/hardware-native /$src/tests/controls-probe.cpp -o /$out/controls-probe
chroot "$sdk" strip /$out/controls-probe
mkdir -p build/m151-preflight-r8-$a
cp "$sdk/$out/zuno-settings" "$sdk/$out/controls-probe" build/m151-preflight-r8-$a/
cp "$sdk/$src/controls/target/release/zuno-controls" build/m151-preflight-r8-$a/
cp tests/m151-input-menu/ui.cpp "$sdk/$src/tests/input-menu-ui.cpp"
chroot "$sdk" sh -c "c++ -std=c++20 -Os -Wall -Wextra -Werror -I/$src/hardware-native /$src/tests/input-menu-ui.cpp /$src/hardware-native/desktop.cpp -o /$out/input-menu-ui-test \$(pkg-config --cflags --libs cairo libjpeg pangocairo dbus-1)"
chroot "$sdk" /$out/input-menu-ui-test /$out
cp tests/m151-input/layouts.cpp "$sdk/$src/tests/layouts.cpp"
chroot "$sdk" sh -c "c++ -std=c++20 -Os -Wall -Wextra -Werror -I/$src/hardware-native /$src/tests/layouts.cpp /$src/hardware-native/desktop.cpp -o /$out/layouts-test \$(pkg-config --cflags --libs cairo libjpeg pangocairo dbus-1 xkbcommon)"
chroot "$sdk" /$out/layouts-test /$out
echo M1410_PREFLIGHT_PASS "$a"
