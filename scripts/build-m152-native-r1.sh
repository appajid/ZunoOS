#!/bin/bash
set -euo pipefail
a=$1
: # M15.1 accepted source/profile identity bound separately before cloning.
sdk=/var/tmp/zuno-compiler.m4-$a
for n in dev proc sys;do mountpoint -q "$sdk/$n" || mount --bind /$n "$sdk/$n";done
src=src-m152-preflight-r1;out=out-m152-preflight-r1
[ ! -e "$sdk/$src" ];mkdir "$sdk/$src"
cp -a hardware-native "$sdk/$src/hardware-native";cp -a tests/m1410 "$sdk/$src/tests"
cp tests/m151/system.cpp "$sdk/$src/tests/system.cpp"
mkdir -p "$sdk/usr/share/zunoos/branding" "$sdk/usr/share/zunoos/wallpapers"
install -m444 assets/wallpapers/library-v1/*.jpg "$sdk/usr/share/zunoos/wallpapers/"
install -m444 assets/wallpapers/zuno-waves-1280.png "$sdk/usr/share/zunoos/branding/wallpaper.png"
chroot "$sdk" sh /$src/hardware-native/build.sh /$src/hardware-native /$out
python3 - "$a" <<'RUST'
from pathlib import Path
import sys,hashlib,json
arch=sys.argv[1];sdk=Path('/var/tmp/zuno-compiler.m4-'+arch);old=sdk/'src-m151-preflight-r8/controls'
for p in Path('controls').rglob('*'):
 if p.is_file() and 'target' not in p.parts:assert p.read_bytes()==(old/p.relative_to('controls')).read_bytes()
b=old/'target/release/zuno-controls';assert b.read_bytes()==Path('build/m1410-r2-'+arch+'/zuno-controls').read_bytes()
Path('evidence/m15.2-r1/'+arch+'-rust-reuse.json').write_text(json.dumps({'result':'verified','source_SDK':'src-m151-preflight-r8/controls','binary_sha256':hashlib.sha256(b.read_bytes()).hexdigest(),'reason':'Rust source unchanged; repeat cached native cargo tests and reuse exact prior release binary'},indent=2)+'\n')
RUST
chroot "$sdk" sh -c "cd /src-m151-preflight-r8/controls && cargo test --offline --locked"
chroot "$sdk" sh -c "c++ -std=c++20 -Os -Wall -Wextra -Werror -I/$src/hardware-native \$(pkg-config --cflags cairo libjpeg pangocairo dbus-1) -c /$src/hardware-native/desktop.cpp -o /$out/desktop-unit.o"
chroot "$sdk" sh -c "c++ -std=c++20 -Os -Wall -Wextra -Werror -I/$src/hardware-native /$src/tests/system.cpp /$out/desktop-unit.o -o /$out/system-test \$(pkg-config --cflags --libs cairo libjpeg pangocairo dbus-1)"
chroot "$sdk" /$out/system-test
chroot "$sdk" sh -c "c++ -std=c++20 -Os -Wall -Wextra -Werror -I/$src/hardware-native /$src/tests/report.cpp -o /$out/report-test"
chroot "$sdk" /$out/report-test
for spec in 'm151-final-r6/files-r2.cpp' 'm10.2/search.cpp' 'm151/appearance.cpp' 'm151/recent.cpp' 'm151/quick.cpp' 'm151/keyboard.cpp' 'm10.7/panels.cpp' 'm10.8/trash.cpp';do
 name=${spec//\//_};name=${name//./_};name=${name%_cpp};cp "tests/$spec" "$sdk/$src/tests/$name.cpp"
 chroot "$sdk" sh -c "c++ -std=c++20 -Os -Wall -Wextra -Werror -I/$src/hardware-native /$src/tests/$name.cpp /$out/desktop-unit.o -o /$out/$name-test \$(pkg-config --cflags --libs cairo libjpeg pangocairo dbus-1)"
 chroot "$sdk" /$out/$name-test
done
cp tests/m151-final-r6/skin.cpp "$sdk/$src/tests/skin.cpp"
chroot "$sdk" sh -c "c++ -std=c++20 -Os -Wall -Wextra -Werror -I/$src/hardware-native /$src/tests/skin.cpp /$out/desktop-unit.o -o /$out/skin-test \$(pkg-config --cflags --libs cairo libjpeg pangocairo dbus-1)"
chroot "$sdk" /$out/skin-test
cp tests/m151/notifications.cpp "$sdk/$src/tests/skin-notifications.cpp"
chroot "$sdk" sh -c "c++ -std=c++20 -Os -Wall -Wextra -Werror -I/$src/hardware-native /$src/tests/skin-notifications.cpp /$src/hardware-native/notifications.cpp /$out/desktop-unit.o -o /$out/skin-notifications-test \$(pkg-config --cflags --libs cairo dbus-1 libjpeg pangocairo)"
chroot "$sdk" /$out/skin-notifications-test
for test in clock-menu wallpapers;do
 cp "tests/m151/$test.cpp" "$sdk/$src/tests/$test.cpp"
 chroot "$sdk" sh -c "c++ -std=c++20 -Os -Wall -Wextra -Werror -I/$src/hardware-native /$src/tests/$test.cpp /$out/desktop-unit.o -o /$out/$test-test \$(pkg-config --cflags --libs cairo libjpeg pangocairo dbus-1)"
 chroot "$sdk" /$out/$test-test /$out
done
flags=;[ "$a" != arm64 ] || flags='-Wl,-z,max-page-size=4096,-z,separate-code'
chroot "$sdk" c++ -std=c++20 -Os -Wall -Wextra -Werror $flags -I/$src/hardware-native /$src/tests/controls-probe.cpp -o /$out/controls-probe
chroot "$sdk" strip /$out/controls-probe
mkdir -p build/m152-native-r1-$a
cp "$sdk/$out/zuno-settings" "$sdk/$out/controls-probe" build/m152-native-r1-$a/
cp "$sdk/src-m151-preflight-r8/controls/target/release/zuno-controls" build/m152-native-r1-$a/
cp tests/m151-input-menu/ui.cpp "$sdk/$src/tests/input-menu-ui.cpp"
chroot "$sdk" sh -c "c++ -std=c++20 -Os -Wall -Wextra -Werror -I/$src/hardware-native /$src/tests/input-menu-ui.cpp /$out/desktop-unit.o -o /$out/input-menu-ui-test \$(pkg-config --cflags --libs cairo libjpeg pangocairo dbus-1)"
chroot "$sdk" /$out/input-menu-ui-test /$out
cp tests/m151-input/layouts.cpp "$sdk/$src/tests/layouts.cpp"
chroot "$sdk" sh -c "c++ -std=c++20 -Os -Wall -Wextra -Werror -I/$src/hardware-native /$src/tests/layouts.cpp /$out/desktop-unit.o -o /$out/layouts-test \$(pkg-config --cflags --libs cairo libjpeg pangocairo dbus-1 xkbcommon)"
chroot "$sdk" /$out/layouts-test /$out
cp tests/m151-final-r6/gallery.cpp "$sdk/$src/tests/gallery.cpp"
chroot "$sdk" sh -c "c++ -std=c++20 -Os -Wall -Wextra -Werror -I/$src/hardware-native /$src/tests/gallery.cpp /$out/desktop-unit.o -o /$out/gallery-test \$(pkg-config --cflags --libs cairo libjpeg pangocairo dbus-1)"
chroot "$sdk" /$out/gallery-test /$out
echo M1410_PREFLIGHT_PASS "$a"

cp tests/m152/navigation.cpp "$sdk/$src/tests/navigation.cpp"
for version in before after;do
 inc=/$src/hardware-native;[ "$version" != before ] || inc=/src-m151-preflight-r9/hardware-native
 chroot "$sdk" sh -c "c++ -std=c++20 -Os -Wall -Wextra -Werror -I$inc /$src/tests/navigation.cpp -o /$out/navigation-$version \$(pkg-config --cflags --libs cairo libjpeg pangocairo dbus-1)"
 for mode in navigation render;do
  if [ "$version" = before ];then
   set +e
   chroot "$sdk" /$out/navigation-$version "$mode" /$out > "evidence/m15.2-r1/$a-before-$mode.log" 2>&1
   code=$?;set -e
   echo "$code" > "evidence/m15.2-r1/$a-before-$mode.exit"
   [ "$code" = 1 ]
  else chroot "$sdk" /$out/navigation-$version "$mode" /$out;fi
 done
done
python3 - "$a" <<'CHECK'
from pathlib import Path
import sys
sdk=Path('/var/tmp/zuno-compiler.m4-'+sys.argv[1])
for n in ['keyboard-pane.hpp','session.cpp']:assert (sdk/'src-m151-preflight-r9/hardware-native'/n).read_bytes()==Path('evidence/m15.2-r1/source-before',n).read_bytes()
CHECK
echo M152_COMPLETE_NATIVE_PASS "$a"
