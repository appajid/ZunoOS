#!/bin/bash
set -euo pipefail
a=$1;d=build/m145-r2-$a;e=evidence/m14.5-r2
L=$(losetup --find --show --partscan build/m145-r2-stage-$a/stage.img);part=$L;[ "$a" != amd64 ] || part=${L}p1
r=$(mktemp -d);mount "$part" "$r";cleanup(){ umount "$r";losetup -d "$L";rmdir "$r";};trap cleanup EXIT
mkdir -p "$r/usr/lib/zunoos/qa"
install -m755 tests/m145/lifecycle-r2.sh "$r/usr/lib/zunoos/qa/session-lifecycle-m145-r2"
cp build/m145-r2-common/zuno-session-lifecycle_0.14.5+qa1_all.deb "$r/tmp/m145.deb"
chroot "$r" dpkg -i /tmp/m145.deb;rm "$r/tmp/m145.deb"
chroot "$r" systemd-analyze verify zuno-session.service zuno-app.service zuno-session-guard.service > "$e/$a-unit-verify.txt" 2>&1
cleanup;trap - EXIT
