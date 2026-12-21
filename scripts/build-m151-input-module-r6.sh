#!/bin/bash
set -euo pipefail
a=$1;sdk=/var/tmp/zuno-compiler.m4-$a;src=src-m151-input-module-r6;out=out-m151-input-module-r6
[ ! -e "$sdk/$src" ];mkdir "$sdk/$src" "$sdk/$out"
cp -a hardware-native "$sdk/$src/";cp -a compositor/input "$sdk/$src/module";cp tests/m151-final-r6/input-rules.cpp "$sdk/$src/"
chroot "$sdk" sh -c 'test "$(pkg-config --modversion libweston-14)" = 14.0.2'
flags=;[ "$a" != arm64 ] || flags='-Wl,-z,max-page-size=4096,-z,separate-code'
chroot "$sdk" sh -c "c++ -std=c++20 -Os -flto -fPIC -fvisibility=hidden -shared -Wall -Wextra -Werror $flags -I/$src/hardware-native /$src/module/keyboard.cpp -o /$out/keyboard.so \$(pkg-config --cflags --libs libweston-14 wayland-server xkbcommon)"
chroot "$sdk" strip /$out/keyboard.so
chroot "$sdk" sh -c "c++ -std=c++20 -Os -Wall -Wextra -Werror -I/$src/hardware-native -I/$src/module /$src/input-rules.cpp -o /$out/input-rules-test \$(pkg-config --cflags --libs libweston-14 wayland-server xkbcommon)"
chroot "$sdk" /$out/input-rules-test
python3 - "$a" "$sdk/$out/keyboard.so" <<'CHECK'
from pathlib import Path
import sys,json,hashlib
p=Path(sys.argv[2]);assert p.stat().st_size<=128*1024
Path('evidence/m15.1-r6/'+sys.argv[1]+'-input-module.json').write_text(json.dumps({'result':'verified','bytes':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'source_SDK':'src-m151-input-module-r6','module_source_sha256':hashlib.sha256(Path('compositor/input/keyboard.cpp').read_bytes()).hexdigest()},indent=2)+'\n')
CHECK
