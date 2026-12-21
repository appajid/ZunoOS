#!/bin/sh
set -eu
arch=$1;out=build/m10.10-minimal-$arch;disk=rootfs.ext4;[ "$arch" != amd64 ] || disk=zunoos-m8-thinkpad-bios.img
exec 9>"/run/lock/zuno-minimal-$arch-canonical.lock";flock -n 9 || { echo IMAGE_ALREADY_IN_USE;exit 73; }
L=$(losetup --find --show --partscan "$out/$disk");p=$L;[ "$arch" != amd64 ] || p=${L}p1
r=$(mktemp -d);trap 'mountpoint -q "$r" && umount "$r" || :;losetup -d "$L";rmdir "$r"' EXIT
mount "$p" "$r"
install -m755 build/m10.10-final-$arch/m110-a11y-gui build/m10.10-final-$arch/m110-a11y-denied "$r/usr/lib/zunoos/"
install -m755 tests/m10.10/agent.sh "$r/usr/lib/zunoos/m110-test-agent"
chroot "$r" /usr/bin/zuno-app-runtime verify
chroot "$r" ldd /usr/lib/zunoos/zuno-shell
systemd-analyze --root="$r" verify zuno-session.service zuno-a11y-bus.socket zuno-a11y-bus.service zuno-session-bus.service
python3 scripts/m103-user-tree.py "$r/var/lib/zuno-user" "$out/closure-user-final.json";cmp "$out/closure-user-before.json" "$out/closure-user-final.json"
sync;umount "$r";e2fsck -fn "$p";echo M110_CANDIDATE_FINALIZED "$arch"
