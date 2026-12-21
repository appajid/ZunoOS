#!/bin/sh
set -eu
arch=$1;out=build/m10.10-a11y-standard-$arch;disk=rootfs.ext4;[ "$arch" != amd64 ] || disk=zunoos-m8-thinkpad-bios.img
[ -f "$out/.fresh-a11y-test" ];L=$(losetup --find --show --partscan "$out/$disk");p=$L;[ "$arch" != amd64 ] || p=${L}p1
r=$(mktemp -d);trap 'mountpoint -q "$r" && umount "$r" || :;losetup -d "$L";rmdir "$r"' EXIT
mount "$p" "$r"
cmp tests/m10.10/agent.sh "$r/usr/lib/zunoos/m110-test-agent"
python3 scripts/m103-user-tree.py "$r/var/lib/zuno-user" "$out/user-before.json"
for f in zuno-shell libzuno-accessibility.so zuno-accessibility-broker;do sha256sum "$r/usr/lib/zunoos/$f";done > "$out/native-before.sha256"
# Test-only observer uses the standard discovery route instead of a known address.
sed 's/ AT_SPI_BUS_ADDRESS=unix:path=\/run\/zuno-a11y\/bus//g' tests/m10.10/agent.sh > "$r/usr/lib/zunoos/m110-test-agent"
chmod 755 "$r/usr/lib/zunoos/m110-test-agent"
python3 scripts/m103-user-tree.py "$r/var/lib/zuno-user" "$out/user-after.json";cmp "$out/user-before.json" "$out/user-after.json"
for f in zuno-shell libzuno-accessibility.so zuno-accessibility-broker;do sha256sum "$r/usr/lib/zunoos/$f";done > "$out/native-after.sha256";cmp "$out/native-before.sha256" "$out/native-after.sha256"
sync;umount "$r";rm "$out/.fresh-a11y-test";echo M110_STANDARD_DISCOVERY_FIXTURE_READY "$arch"
