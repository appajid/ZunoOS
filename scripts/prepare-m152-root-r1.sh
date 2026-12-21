#!/bin/bash
set -euo pipefail
a=$1;E=evidence/m15.2-r1;D=build/m152-r1-$a;B=build/m152-native-r1-$a
[ "$(cat "$E/$a-native.exit")" = 0 ]
[ -f "$E/input-clones.json" ]
install -m555 "$B/zuno-settings" "$D/zuno-settings"
L=$(losetup --find --show --partscan build/m152-r1-stage-$a/stage.img);part=$L;[ "$a" != amd64 ] || part=${L}p1
r=$(mktemp -d);mount "$part" "$r"
cleanup(){ umount "$r";losetup -d "$L";rmdir "$r";};trap cleanup EXIT
for f in usr/lib/zunoos/zuno-shell usr/lib/zunoos/zuno-picker usr/lib/zunoos/settings/zuno-settings usr/share/zuno/sample-bundle/zuno-settings;do rm -f "$r/$f";install -m755 "$B/zuno-settings" "$r/$f";done
h=$(sha256sum "$B/zuno-settings" | cut -d' ' -f1)
for f in usr/lib/zunoos/settings/manifest usr/share/zuno/sample-bundle/manifest;do sed -i "s/^sha256=.*/sha256=$h/" "$r/$f";done
[ "$(cat "$r/usr/lib/zunoos/system-version")" = v1 ]
chroot "$r" systemd-analyze verify zuno-session.service zuno-app.service zuno-session-bus.service > "$E/$a-unit-verify.txt" 2>&1
mksquashfs "$r" "$D/root-v1.squashfs" -comp gzip -Xcompression-level 1 -b 131072 -processors 2 -noappend -no-progress
cleanup;trap - EXIT
python3 scripts/record_m9_payload.py "$D" v1
echo 0 > "$E/$a-payload-ready.exit"
# Host installs/reads back the root and makes fresh writable case clones.
until [ -f "$E/$a-case-clones.exit" ];do sleep 3;done
L=$(losetup --find --show --partscan "$D/user.img");r=$(mktemp -d);mount ${L}p3 "$r"
cleanup(){ umount "$r";losetup -d "$L";rmdir "$r";};trap cleanup EXIT
cp "$D/observer-initrd.img" "$r/m147-observer-initrd"
sed -i 's@initrd ($sysroot)/boot/zuno-initrd@initrd ($bootstate)/m147-observer-initrd@;/^linux /s/$/ zuno.qa=1/' "$r/grub/grub.cfg"
sync -f "$r";cleanup;trap - EXIT
echo 0 > "$E/$a-cases-ready.exit"
