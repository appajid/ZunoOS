#!/bin/sh
set -eu
arch=$1;case "$arch" in arm64|amd64);;*)exit 64;;esac
out=build/m11-candidate-r6-$arch;disk=$out/rootfs.ext4;[ "$arch" != amd64 ] || disk=$out/zunoos-m8-thinkpad-bios.img
L=$(losetup --find --show --partscan "$disk");p=$L;[ "$arch" != amd64 ] || p=${L}p1;r=$(mktemp -d)
trap 'mountpoint -q "$r" && umount "$r" || :;losetup -d "$L";rmdir "$r"' EXIT
mount "$p" "$r"
bin=build/m11-native-bins-$arch
for f in usr/lib/zunoos/zuno-shell usr/lib/zunoos/zuno-picker usr/share/zuno/sample-bundle/zuno-settings usr/lib/zunoos/settings/zuno-settings;do rm "$r/$f";done
install -m755 "$bin/zuno-settings" "$r/usr/lib/zunoos/zuno-shell"
for f in usr/lib/zunoos/zuno-picker usr/share/zuno/sample-bundle/zuno-settings usr/lib/zunoos/settings/zuno-settings;do ln "$r/usr/lib/zunoos/zuno-shell" "$r/$f";done
sha=$(sha256sum "$bin/zuno-settings" | cut -d' ' -f1);sed -i "s/^sha256=.*/sha256=$sha/" "$r/usr/share/zuno/sample-bundle/manifest"
cp "$r/usr/share/zuno/sample-bundle/manifest" "$r/usr/lib/zunoos/settings/manifest"
install -m755 "$bin/zuno-controls" "$r/usr/lib/zunoos/zuno-controls"
install -m755 build/m11-r4-bin-$arch/zuno-compat "$r/usr/lib/zunoos/zuno-compat"
install -m755 tests/m11/agent.sh "$r/usr/lib/zunoos/m11-test-agent"
if [ "$arch" = arm64 ];then
 [ -f build/m11-wine-fix/zuno-wine-arm64-unwind-fix-layout.deb ]
 chroot "$r" dpkg --audit
 cp build/m11-wine-fix/zuno-wine-arm64-unwind-fix-layout.deb "$r/tmp/zuno-wine-fix.deb"
 chroot "$r" dpkg -i /tmp/zuno-wine-fix.deb
 rm "$r/tmp/zuno-wine-fix.deb"
fi
chroot "$r" /sbin/ldconfig -X
chroot "$r" /usr/lib/systemd/systemd-update-done
systemd-analyze --root="$r" verify zuno-notepad@prepare.service zuno-m11-test.service
sync -f "$r";umount "$r";e2fsck -fn "$p";echo M11_CANDIDATE_PREPARED "$arch"
