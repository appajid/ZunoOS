#!/bin/bash
set -euo pipefail
a=$1;E=evidence/m15.1-input-menu-v1;D=build/m151-compact-v3-$a;sdk=/var/tmp/zuno-compiler.m4-$a
[ "$(cat "$E/$a-native-r6.exit")" = 0 ];mkdir -p "$D";[ -z "$(ls -A "$D")" ]
for f in hardware-native/*;do [ ! -f "$f" ] || cmp "$f" "$sdk/src-m151-input-menu-v6/$f";done
r=/var/tmp/zuno-compact-root-v3-$a;[ ! -e "$r" ]
# Independent SSD working copy avoids rereading the unchanged root over 9p/HD2.
cp -a --reflink=auto /var/tmp/zuno-input-root-v4-$a "$r"
B=$sdk/out-m151-input-menu-v6/product/zuno-settings
for f in usr/lib/zunoos/zuno-shell usr/lib/zunoos/zuno-picker usr/lib/zunoos/settings/zuno-settings usr/share/zuno/sample-bundle/zuno-settings;do rm -f "$r/$f";install -m755 "$B" "$r/$f";done
hash=$(sha256sum "$B" | cut -d' ' -f1)
for f in usr/lib/zunoos/settings/manifest usr/share/zuno/sample-bundle/manifest;do sed -i "s/^sha256=.*/sha256=$hash/" "$r/$f";done
install -m644 config/input/session-bus-menu-v1.conf "$r/etc/zunoos/session-bus.conf"
chroot "$r" systemd-analyze verify zuno-session.service zuno-session-bus.service > "$E/$a-unit-verify.log" 2>&1
mksquashfs "$r" "$D/root-v1.squashfs" -comp gzip -Xcompression-level 1 -b 131072 -processors 2 -noappend -no-progress > "$E/$a-root-build.log" 2>&1
sha256sum "$D/root-v1.squashfs" > "$E/$a-root.sha256";chmod 444 "$D/root-v1.squashfs"
python3 - "$a" <<'PY'
from pathlib import Path
import sys,json,hashlib
arch=sys.argv[1];sdk=Path('/var/tmp/zuno-compiler.m4-'+arch);p=sdk/'out-m151-input-menu-v6/product/zuno-settings';b=p.read_bytes();old=Path('build/m151-input-v4-'+arch+'/root-v1.squashfs')
assert len(b)-Path('build/m1410-r2-'+arch+'/zuno-settings').stat().st_size<=64*1024
assert Path('build/m151-compact-v3-'+arch+'/root-v1.squashfs').stat().st_size-old.stat().st_size<=256*1024
Path('evidence/m15.1-input-menu-v1/'+arch+'-native-product.json').write_text(json.dumps({'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()},indent=2)+'\n')
PY
printf '0\n' > "$E/$a-root-ready.exit"
echo COMPACT_ROOT_READY "$a"
