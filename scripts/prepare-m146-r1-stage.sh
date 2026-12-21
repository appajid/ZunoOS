#!/bin/bash
set -euo pipefail
a=$1;e=evidence/m14.6-r1
L=$(losetup --find --show --partscan build/m146-r1-stage-$a/stage.img);part=$L;[ "$a" != amd64 ] || part=${L}p1
r=$(mktemp -d);mount "$part" "$r";cleanup(){ umount "$r";losetup -d "$L";rmdir "$r";};trap cleanup EXIT
install -m755 tests/m146/bus-policy-r1.sh "$r/usr/lib/zunoos/qa/bus-policy-m146-r1"
cp build/m146-r1-common/zuno-session-bus-policy_0.14.6+qa1_all.deb "$r/tmp/m146.deb"
chroot "$r" dpkg -i /tmp/m146.deb;rm "$r/tmp/m146.deb"
chroot "$r" systemd-analyze verify zuno-session.service zuno-app.service zuno-session-guard.service zuno-session-bus.service > "$e/$a-unit-verify.txt" 2>&1
cleanup;trap - EXIT
