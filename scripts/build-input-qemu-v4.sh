#!/bin/bash
set -euo pipefail
a=$1;E=evidence/m15.1-input-v1;D=build/m151-input-v4-$a;sdk=/var/tmp/zuno-compiler.m4-$a
[ "$(cat "$E/$a-native-r4.exit")" = 0 ];mkdir "$D"
for f in hardware-native/*;do [ ! -f "$f" ] || cmp "$f" "$sdk/src-m151-input-v4/$f";done
cmp compositor/input/keyboard.cpp "$sdk/src-m151-input-v4/module/keyboard.cpp"
r=/var/tmp/zuno-input-root-v4-$a;[ ! -e "$r" ]
unsquashfs -no-progress -processors 2 -d "$r" build/m151-wallpaper-library-v1-$a/root-v1.squashfs > "$E/$a-root-extract.log" 2>&1
B=$sdk/out-m151-input-v4/product/zuno-settings
for f in usr/lib/zunoos/zuno-shell usr/lib/zunoos/zuno-picker usr/lib/zunoos/settings/zuno-settings usr/share/zuno/sample-bundle/zuno-settings;do rm -f "$r/$f";install -m755 "$B" "$r/$f";done
hash=$(sha256sum "$B" | cut -d' ' -f1)
for f in usr/lib/zunoos/settings/manifest usr/share/zuno/sample-bundle/manifest;do sed -i "s/^sha256=.*/sha256=$hash/" "$r/$f";done
install -m755 "$sdk/out-m151-input-v4/keyboard.so" "$r/usr/lib/zunoos/compositor/keyboard.so"
install -m644 config/input/compositor.conf "$r/etc/systemd/system/zuno-session.service.d/zz-m151-input.conf"
mkdir -p "$r/usr/share/fonts/truetype/zuno-indic" "$r/usr/share/doc/zuno-indic-fonts"
install -m644 assets/fonts/indic-v1/*.ttf "$r/usr/share/fonts/truetype/zuno-indic/"
install -m644 assets/fonts/indic-v1/COPYRIGHT "$r/usr/share/doc/zuno-indic-fonts/copyright"
chroot "$r" fc-cache -f
chroot "$r" systemd-analyze verify zuno-session.service zuno-session-bus.service > "$E/$a-unit-verify.log" 2>&1
mksquashfs "$r" "$D/root-v1.squashfs" -comp gzip -Xcompression-level 1 -b 131072 -processors 2 -noappend -no-progress > "$E/$a-root-build.log" 2>&1
sha256sum "$D/root-v1.squashfs" > "$E/$a-root.sha256";chmod 444 "$D/root-v1.squashfs"
python3 - "$a" <<'PY'
from pathlib import Path
import sys,json,hashlib
arch=sys.argv[1];sdk=Path('/var/tmp/zuno-compiler.m4-'+arch)
rows={}
for name,path in [('product',sdk/'out-m151-input-v4/product/zuno-settings'),('keyboard_module',sdk/'out-m151-input-v4/keyboard.so')]:
 b=path.read_bytes();rows[name]={'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
assert rows['keyboard_module']['bytes']<=128*1024
assert rows['product']['bytes']-Path('build/m1410-r2-'+arch+'/zuno-settings').stat().st_size<=64*1024
Path('evidence/m15.1-input-v1/'+arch+'-native-products.json').write_text(json.dumps(rows,indent=2)+'\n')
PY
printf '0\n' > "$E/$a-root-ready.exit"
echo INPUT_ROOT_READY "$a"
