#!/bin/sh
set -eu
arch=$1;case "$arch" in arm64)disk=rootfs.ext4;;amd64)disk=zunoos-m8-thinkpad-bios.img;;*)exit 64;;esac
repo=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd);out="$repo/build/m10.10-r3-$arch";bin="$repo/build/m10.10-r3-$arch-bin"
[ -f "$out/.fresh-m110-clone" ] && [ ! -L "$out/$disk" ] && [ -f "$out/$disk" ] && [ -f "$bin/zuno-settings" ] && [ -f "$bin/desktop-shell.so" ]
L=$(losetup --find --show --partscan "$out/$disk");part=$L;[ "$arch" != amd64 ] || part=${L}p1
root=$(mktemp -d);cleanup(){ mountpoint -q "$root" && umount "$root" || :;losetup -d "$L";rmdir "$root";};trap cleanup EXIT
mount "$part" "$root"
[ "$(cat "$root/etc/zunoos-m8-diagnostic")" = experimental-test-media-only ]
python3 "$repo/scripts/m103-user-tree.py" "$root/var/lib/zuno-user" "$out/user-tree-before-patch.json"
for f in usr/lib/zunoos/zuno-shell usr/lib/zunoos/zuno-picker usr/share/zuno/sample-bundle/zuno-settings;do install -m755 "$bin/zuno-settings" "$root/$f";done
sha=$(sha256sum "$bin/zuno-settings");sha=${sha%% *};sed -i "s/^sha256=.*/sha256=$sha/" "$root/usr/share/zuno/sample-bundle/manifest"
module=$(find "$root/usr/lib" -path '*/weston/desktop-shell.so');[ -f "$module" ];cp "$module" "$out/desktop-shell-before.so";install -m755 "$bin/desktop-shell.so" "$module"
install -m755 "$bin/m109-notify-test" "$root/usr/lib/zunoos/m109-notify-test"
install -m755 "$repo/tests/m10.10/agent.sh" "$root/usr/lib/zunoos/m110-test-agent"
install -m644 "$repo/tests/m10.10/agent.service" "$root/etc/systemd/system/m110-test-agent.service"
ln -s ../m110-test-agent.service "$root/etc/systemd/system/multi-user.target.wants/m110-test-agent.service"
install -m755 "$bin/zuno-unlock" "$root/usr/lib/zunoos/zuno-unlock"
install -m644 "$repo/config/desktop/pam-unlock" "$root/etc/pam.d/zuno-unlock"
install -m644 "$repo/config/desktop/zuno-unlock.socket" "$repo/config/desktop/zuno-unlock@.service" "$repo/config/desktop/zuno-session-bus.service" "$root/etc/systemd/system/"
mkdir -p "$root/etc/zunoos" "$root/etc/systemd/system/zuno-session.service.d" "$root/etc/systemd/system/zuno-app.service.d" "$root/etc/systemd/system/sockets.target.wants"
install -m644 "$repo/config/desktop/session-bus.conf" "$root/etc/zunoos/session-bus.conf"
ln -s ../zuno-unlock.socket "$root/etc/systemd/system/sockets.target.wants/zuno-unlock.socket"
printf '[Unit]\nRequires=zuno-session-bus.service zuno-unlock.socket\nAfter=zuno-session-bus.service zuno-unlock.socket\n[Service]\nEnvironment=DBUS_SESSION_BUS_ADDRESS=unix:path=/run/zuno-bus/bus\nRuntimeDirectory=zuno-lock\nRuntimeDirectoryMode=0750\nRuntimeDirectoryPreserve=yes\nReadWritePaths=/run/zuno-lock\n' > "$root/etc/systemd/system/zuno-session.service.d/m110.conf"
printf '[Service]\nEnvironment=DBUS_SESSION_BUS_ADDRESS=unix:path=/run/zuno-bus/bus\n' > "$root/etc/systemd/system/zuno-app.service.d/m110.conf"
# Only this experimental fixture receives a known synthetic password. Never reuse it for users.
printf 'zuno:ZunoTest42\n' | chroot "$root" chpasswd
# Disable the unauthenticated root diagnostic menu in these desktop fixtures.
rm -f "$root/etc/systemd/system/multi-user.target.wants/zuno-hardware-menu.service"
ln -sf /dev/null "$root/etc/systemd/system/zuno-hardware-menu.service"
# Remove test-media root-autologin overrides, preserving passworded gettys.
find "$root/etc/systemd/system" -type f -name '*.conf' -exec grep -l -- '--autologin root' {} + > "$out/disabled-root-autologin.txt" || :
while IFS= read -r file;do cp "$file" "$out/$(basename "$(dirname "$file")")-$(basename "$file").before";rm "$file";done < "$out/disabled-root-autologin.txt"
python3 "$repo/scripts/m103-user-tree.py" "$root/var/lib/zuno-user" "$out/user-tree-after-patch.json"
cmp "$out/user-tree-before-patch.json" "$out/user-tree-after-patch.json"
chroot "$root" dpkg-query -W '-f=${binary:Package}\t${Version}\t${Architecture}\n' > "$out/packages.tsv"
sync;umount "$root";e2fsck -fn "$part"
cleanup;trap - EXIT
sha256sum "$out/$disk" > "$out/image.sha256"
rm "$out/.fresh-m110-clone"
printf 'M110_IMAGE_PATCHED %s\n' "$arch"
