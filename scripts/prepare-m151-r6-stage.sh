#!/bin/bash
set -euo pipefail
a=$1;D=build/m151-r6-$a;E=evidence/m15.1-r6;B=build/m151-preflight-r9-$a
[ "$a" != amd64 ] || B=build/m151-preflight-r9-$a
[ "$a" != amd64 ] || [ "$(cat "$E/amd64-preflight-r9.exit")" = 0 ]
[ "$(cat "$E/$a-preflight-r9.exit")" = 0 ]
install -m555 "$B/zuno-settings" "$D/zuno-settings"
cmp "$B/zuno-controls" build/m1410-r2-$a/zuno-controls
install -m555 "$B/zuno-controls" "$D/zuno-controls"
L=$(losetup --find --show --partscan build/m151-r6-stage-$a/stage.img);part=$L;[ "$a" != amd64 ] || part=${L}p1
r=$(mktemp -d);mount "$part" "$r";cleanup(){ umount "$r";losetup -d "$L";rmdir "$r";};trap cleanup EXIT
for f in usr/lib/zunoos/zuno-shell usr/lib/zunoos/zuno-picker usr/lib/zunoos/settings/zuno-settings usr/share/zuno/sample-bundle/zuno-settings;do rm -f "$r/$f";install -m755 "$B/zuno-settings" "$r/$f";done
install -m755 "$B/zuno-controls" "$r/usr/lib/zunoos/zuno-controls"
hash=$(sha256sum "$B/zuno-settings" | cut -d' ' -f1)
for f in usr/lib/zunoos/settings/manifest usr/share/zuno/sample-bundle/manifest;do sed -i "s/^sha256=.*/sha256=$hash/" "$r/$f";done
mkdir -p "$r/etc/systemd/system/zuno-session-bus.service.d" "$r/etc/systemd/system/zuno-session.service.d" "$r/usr/share/zunoos"
install -m644 config/appearance/bus.conf "$r/etc/systemd/system/zuno-session-bus.service.d/zz-m151-appearance.conf"
install -m644 config/appearance/session.conf "$r/etc/systemd/system/zuno-session.service.d/zz-m151-appearance.conf"
install -m644 config/appearance/dark "$r/usr/share/zunoos/appearance-default"
mkdir -p "$r/usr/share/zunoos/wallpapers"
install -m644 assets/wallpapers/library-v1/*.jpg "$r/usr/share/zunoos/wallpapers/"
[ "$(cat "$E/$a-input-headless.exit")" = 0 ]
sdk=/var/tmp/zuno-compiler.m4-$a
python3 - "$a" "$sdk/out-m151-input-module-r6/keyboard.so" <<'CHECK'
from pathlib import Path
import sys,json,hashlib
r=json.loads(Path('evidence/m15.1-r6/'+sys.argv[1]+'-input-module.json').read_text())
b=Path(sys.argv[2]).read_bytes();assert len(b)==r['bytes'] and hashlib.sha256(b).hexdigest()==r['sha256']
CHECK
mkdir -p "$r/usr/lib/zunoos/compositor" "$r/usr/share/fonts/truetype/zuno-indic" "$r/usr/share/doc/zuno-indic-fonts"
install -m555 "$sdk/out-m151-input-module-r6/keyboard.so" "$D/keyboard.so"
install -m755 "$sdk/out-m151-input-module-r6/keyboard.so" "$r/usr/lib/zunoos/compositor/keyboard.so"
install -m644 config/input/compositor.conf "$r/etc/systemd/system/zuno-session.service.d/zz-m151-input.conf"
install -m644 config/input/session-bus-menu-v1.conf "$r/etc/zunoos/session-bus.conf"
install -m644 assets/fonts/indic-v1/*.ttf "$r/usr/share/fonts/truetype/zuno-indic/"
install -m644 assets/fonts/indic-v1/COPYRIGHT "$r/usr/share/doc/zuno-indic-fonts/copyright"
chroot "$r" fc-cache -f
mkdir "$D/tools"
for f in runtime-probe notify-owner;do install -m555 build/m1410-r2-$a/tools/$f "$D/tools/$f";done
install -m555 "$D/controls-probe" "$D/tools/controls-probe"
install -m555 tests/m1410/agent-r2.sh "$D/tools/agent.sh"
install -m555 tests/m1410/bus-policy-r2.sh "$D/tools/bus-policy.sh"
install -m555 tests/m145/lifecycle-r2.sh "$D/tools/lifecycle.sh"
install -m555 tests/m1410/isolation-r2.sh "$D/tools/isolation.sh"
(cd "$D/tools";sha256sum agent.sh bus-policy.sh lifecycle.sh isolation.sh runtime-probe notify-owner controls-probe > SHA256SUMS)
chmod 444 "$D/tools/SHA256SUMS"
chroot "$r" systemd-analyze verify zuno-update-health.service zuno-session.service zuno-app.service zuno-controls.service zuno-session-bus.service > "$E/$a-unit-verify.txt" 2>&1
cleanup;trap - EXIT
