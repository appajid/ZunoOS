#!/bin/bash
set -euo pipefail
a=$1;D=build/m1410-r2-$a;E=evidence/m14.10-r2;B=build/m1410-preflight-r1-$a
[ "$a" != amd64 ] || B=build/m1410-preflight-r2-$a
[ "$a" != amd64 ] || [ "$(cat "$E/amd64-preflight-r2.exit")" = 0 ]
[ "$(cat "$E/$a-preflight.exit")" = 0 ]
install -m555 "$B/zuno-settings" "$D/zuno-settings"
install -m555 "$B/zuno-controls" "$D/zuno-controls"
L=$(losetup --find --show --partscan build/m1410-r2-stage-$a/stage.img);part=$L;[ "$a" != amd64 ] || part=${L}p1
r=$(mktemp -d);mount "$part" "$r";cleanup(){ umount "$r";losetup -d "$L";rmdir "$r";};trap cleanup EXIT
for f in usr/lib/zunoos/zuno-shell usr/lib/zunoos/zuno-picker usr/lib/zunoos/settings/zuno-settings usr/share/zuno/sample-bundle/zuno-settings;do rm -f "$r/$f";install -m755 "$B/zuno-settings" "$r/$f";done
install -m755 "$B/zuno-controls" "$r/usr/lib/zunoos/zuno-controls"
hash=$(sha256sum "$B/zuno-settings" | cut -d' ' -f1)
for f in usr/lib/zunoos/settings/manifest usr/share/zuno/sample-bundle/manifest;do sed -i "s/^sha256=.*/sha256=$hash/" "$r/$f";done
mkdir "$D/tools"
for f in runtime-probe notify-owner;do install -m555 build/m148-r1-$a/tools/$f "$D/tools/$f";done
install -m555 "$D/controls-probe" "$D/tools/controls-probe"
install -m555 tests/m1410/agent-r2.sh "$D/tools/agent.sh"
install -m555 tests/m1410/bus-policy-r2.sh "$D/tools/bus-policy.sh"
install -m555 tests/m145/lifecycle-r2.sh "$D/tools/lifecycle.sh"
install -m555 tests/m1410/isolation-r2.sh "$D/tools/isolation.sh"
(cd "$D/tools";sha256sum agent.sh bus-policy.sh lifecycle.sh isolation.sh runtime-probe notify-owner controls-probe > SHA256SUMS)
chmod 444 "$D/tools/SHA256SUMS"
chroot "$r" systemd-analyze verify zuno-update-health.service zuno-session.service zuno-app.service zuno-controls.service > "$E/$a-unit-verify.txt" 2>&1
cleanup;trap - EXIT
