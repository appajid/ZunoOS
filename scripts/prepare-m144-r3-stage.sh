#!/bin/bash
set -euo pipefail
a=$1;d=build/m144-r3-$a;e=evidence/m14.4-r3
[ "$(cat "$e/$a-source-proof.exit")" = 0 ]
p=$d/pkg;mkdir -p "$p/DEBIAN" "$p/usr/lib/zunoos/compositor" "$p/etc/systemd/system/zuno-session.service.d"
printf 'Package: zuno-compositor-fixes\nVersion: 0.14.4+qa3\nArchitecture: %s\nMaintainer: ZunoOS Development\nDescription: Bounded compositor teardown correction\n' "$a" > "$p/DEBIAN/control"
install -m755 "$d/desktop-shell.so" "$p/usr/lib/zunoos/compositor/desktop-shell.so"
install -m644 config/desktop/compositor-m144.conf "$p/etc/systemd/system/zuno-session.service.d/zz-m144-compositor.conf"
dpkg-deb --root-owner-group --build "$p" "$d/zuno-compositor-fixes_0.14.4+qa3_$a.deb"
L=$(losetup --find --show --partscan build/m144-r3-stage-$a/stage.img);part=$L;[ "$a" != amd64 ] || part=${L}p1
r=$(mktemp -d);mount "$part" "$r";cleanup(){ umount "$r";losetup -d "$L";rmdir "$r";};trap cleanup EXIT
mkdir -p "$r/usr/lib/zunoos/qa"
install -m755 tests/m144/session-isolation-r3.sh "$r/usr/lib/zunoos/qa/session-isolation-m144-r3"
cp "$d/zuno-compositor-fixes_0.14.4+qa3_$a.deb" "$r/tmp/m144.deb";chroot "$r" dpkg -i /tmp/m144.deb;rm "$r/tmp/m144.deb"
chroot "$r" systemd-analyze verify zuno-session.service zuno-app.service > "$e/$a-unit-verify.txt" 2>&1
cleanup;trap - EXIT
