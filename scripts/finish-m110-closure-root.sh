#!/bin/sh
# Only isolated task-created loop images; never a block device supplied by a user.
set -eu
arch=$1;kind=$2;case "$arch" in arm64|amd64);;*)exit 64;;esac
case "$kind" in canonical)out="build/m10.10-closure-$arch";disk=rootfs.ext4;[ "$arch" != amd64 ] || disk=zunoos-m8-thinkpad-bios.img;[ -f "$out/.fresh-complete" ];;ab)out="build/m10-ab-stage-$arch";disk=stage.img;[ -f "$out/initial-state.tar" ];;*)exit 64;;esac
[ -f "$out/$disk" ] && [ ! -L "$out/$disk" ]
bin="$(readlink -f "build/m10.10-final-$arch")"
for f in zuno-settings libzuno-accessibility.so zuno-accessibility-broker zuno-app-runtime;do [ -f "$bin/$f" ];done
exec 9>"/run/lock/zuno-closure-$arch.lock";flock -n 9 || { echo IMAGE_ALREADY_IN_USE;exit 73; }
L=$(losetup --find --show --partscan "$out/$disk");p=$L;[ "$arch" != amd64 ] || p=${L}p1
r=$(mktemp -d);cleanup(){ for path in "$r/dev/pts" "$r/dev" "$r/proc" "$r/sys" "$r";do mountpoint -q "$path" && umount "$path" || :;done;losetup -d "$L";rmdir "$r";};trap cleanup EXIT
mount "$p" "$r"
python3 scripts/m103-user-tree.py "$r/var/lib/zuno-user" "$out/closure-user-before.json"
chroot "$r" dpkg-query -W '-f=${binary:Package}\t${Version}\t${Architecture}\t${Installed-Size}\n' > "$out/closure-packages-before.tsv"
mount --bind /dev "$r/dev";mount --bind /dev/pts "$r/dev/pts";mount -t proc proc "$r/proc";mount --bind /sys "$r/sys"
printf '#!/bin/sh\nexit 101\n' > "$r/usr/sbin/policy-rc.d";chmod 755 "$r/usr/sbin/policy-rc.d"
rm -f "$r/etc/resolv.conf";cp -L /etc/resolv.conf "$r/etc/resolv.conf"
rm -f "$r/etc/apt/sources.list.d/"*.sources "$r/etc/apt/sources.list.d/"*.list
sed 's@https://snapshot.debian.org@http://snapshot.debian.org@g' config/builder.sources.list > "$r/etc/apt/sources.list"
chroot "$r" apt-get -o Acquire::Check-Valid-Until=false update
chroot "$r" env DEBIAN_FRONTEND=noninteractive apt-get -o Acquire::Check-Valid-Until=false install -y --no-install-recommends dbus-x11 libatk-bridge2.0-0t64 libatspi2.0-0t64 at-spi2-core
# Only the bounded native signed-update fixture omits optional Wine. Canonical keeps it.
if [ "$kind:$arch" = ab:amd64 ];then
 chroot "$r" apt-get purge -y wine wine64 libwine fonts-wine || exit 1
fi
mkdir -p "cache/m10-closure/$arch";cp "$r/var/cache/apt/archives/"*.deb "cache/m10-closure/$arch/" 2>/dev/null || :
chroot "$r" apt-get clean;find "$r/var/lib/apt/lists" -mindepth 1 -delete
rm -f "$r/etc/resolv.conf";ln -s /run/systemd/resolve/stub-resolv.conf "$r/etc/resolv.conf"
umount "$r/dev/pts" "$r/dev" "$r/proc" "$r/sys"
install -m755 "$bin/libzuno-accessibility.so" "$bin/zuno-accessibility-broker" "$bin/m109-notify-test" "$bin/m110-a11y-gui" "$bin/m110-a11y-denied" "$r/usr/lib/zunoos/"
install -m755 "$bin/zuno-app-runtime" "$r/usr/bin/zuno-app-runtime"
# One inode/code image for all built-in roles; the OS slot carries matching Settings.
mkdir -p "$r/usr/lib/zunoos/settings"
rm -f "$r/usr/lib/zunoos/zuno-shell" "$r/usr/lib/zunoos/zuno-picker" "$r/usr/share/zuno/sample-bundle/zuno-settings" "$r/usr/lib/zunoos/settings/zuno-settings"
install -m755 "$bin/zuno-settings" "$r/usr/lib/zunoos/zuno-shell"
for f in usr/lib/zunoos/zuno-picker usr/share/zuno/sample-bundle/zuno-settings usr/lib/zunoos/settings/zuno-settings;do ln "$r/usr/lib/zunoos/zuno-shell" "$r/$f";done
sha=$(sha256sum "$bin/zuno-settings" | cut -d' ' -f1);sed -i "s/^sha256=.*/sha256=$sha/" "$r/usr/share/zuno/sample-bundle/manifest"
cp "$r/usr/share/zuno/sample-bundle/manifest" "$r/usr/lib/zunoos/settings/manifest"
printf 'slot-native-v1\n' > "$r/etc/zunoos-desktop-profile"
install -m644 config/desktop/session-bus.conf config/desktop/accessibility-bus.conf "$r/etc/zunoos/"
install -m644 config/desktop/org.a11y.Bus.service "$r/usr/share/dbus-1/services/"
install -m644 config/desktop/zuno-session-bus.service config/desktop/zuno-a11y-bus.service config/desktop/zuno-a11y-bus.socket "$r/etc/systemd/system/"
mkdir -p "$r/etc/systemd/system/zuno-session.service.d" "$r/etc/systemd/system/zuno-app.service.d" "$r/etc/systemd/system/zuno-picker.service.d" "$r/etc/systemd/system/multi-user.target.wants"
install -m644 config/desktop/accessibility-session.conf "$r/etc/systemd/system/zuno-session.service.d/accessibility.conf"
install -m644 config/desktop/builtin-settings.conf "$r/etc/systemd/system/zuno-app.service.d/builtin.conf"
install -m644 config/desktop/picker-accessibility.conf "$r/etc/systemd/system/zuno-picker.service.d/accessibility.conf"
ln -sf ../zuno-a11y-bus.socket "$r/etc/systemd/system/multi-user.target.wants/zuno-a11y-bus.socket"
install -m755 tests/m10.10/agent.sh "$r/usr/lib/zunoos/m110-test-agent"
python3 scripts/m103-user-tree.py "$r/var/lib/zuno-user" "$out/closure-user-after.json";cmp "$out/closure-user-before.json" "$out/closure-user-after.json"
chroot "$r" dpkg-query -W '-f=${binary:Package}\t${Version}\t${Architecture}\t${Installed-Size}\n' > "$out/closure-packages-after.tsv"
# Verify the built-in app without changing the legacy /opt cache.
chroot "$r" /usr/bin/zuno-app-runtime verify
sync;umount "$r";e2fsck -fn "$p";cleanup;trap - EXIT
[ "$kind" != canonical ] || rm "$out/.fresh-complete"
echo M110_CLOSURE_ROOT_READY "$arch" "$kind"
