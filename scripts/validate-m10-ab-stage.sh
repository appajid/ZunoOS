#!/bin/sh
set -eu
arch=$1;out=build/m10-ab-stage-$arch;L=$(losetup --find --show --partscan "$out/stage.img");p=$L;[ "$arch" != amd64 ] || p=${L}p1
r=$(mktemp -d);trap 'mountpoint -q "$r" && umount "$r" || :;losetup -d "$L";rmdir "$r"' EXIT
mount "$p" "$r"
for f in libzuno-accessibility.so zuno-accessibility-broker m109-notify-test m110-a11y-gui m110-a11y-denied;do cmp "build/m10.10-final-$arch/$f" "$r/usr/lib/zunoos/$f";done
cmp "build/m10.10-final-$arch/zuno-settings" "$r/usr/lib/zunoos/zuno-shell"
cmp "build/m10.10-final-$arch/zuno-app-runtime" "$r/usr/bin/zuno-app-runtime"
for f in zuno-session-bus.service zuno-a11y-bus.service zuno-a11y-bus.socket;do cmp "evidence/m10-closure/frozen-config/$f" "$r/etc/systemd/system/$f";done
cmp tests/m10.10/agent.sh "$r/usr/lib/zunoos/m110-test-agent"
chroot "$r" /usr/bin/zuno-app-runtime verify
systemd-analyze --root="$r" verify zuno-session.service zuno-a11y-bus.socket zuno-a11y-bus.service
sync;umount "$r";e2fsck -fn "$p";echo M10_AB_STAGE_VERIFIED "$arch"
