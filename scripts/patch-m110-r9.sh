#!/bin/sh
set -eu
arch=$1;case "$arch" in arm64)disk=rootfs.ext4;;amd64)disk=zunoos-m8-thinkpad-bios.img;;*)exit 64;;esac
out=$(readlink -f "build/m10.10-r9-$arch");bin=$(readlink -f "build/m10.10-r9-$arch-bin");[ -f "$out/.fresh-r9" ]
L=$(losetup --find --show --partscan "$out/$disk");p=$L;[ "$arch" != amd64 ] || p=${L}p1
r=$(mktemp -d);trap 'mountpoint -q "$r" && umount "$r" || :;losetup -d "$L";rmdir "$r"' EXIT
mount "$p" "$r"
grep -qx 'keymap_options=compose:ralt' "$r/etc/xdg/weston/weston.ini"
python3 scripts/m103-user-tree.py "$r/var/lib/zuno-user" "$out/user-before.json"
for path in usr/lib/zunoos/zuno-shell usr/lib/zunoos/zuno-picker usr/share/zuno/sample-bundle/zuno-settings;do install -m755 "$bin/zuno-settings" "$r/$path";done
install -m755 "$bin/zuno-unlock" "$r/usr/lib/zunoos/zuno-unlock"
sha=$(sha256sum "$bin/zuno-settings" | cut -d' ' -f1);sed -i "s/^sha256=.*/sha256=$sha/" "$r/usr/share/zuno/sample-bundle/manifest"
cmp config/desktop/zuno-unlock@.service "$r/etc/systemd/system/zuno-unlock@.service"
cmp config/desktop/session-bus.conf "$r/etc/zunoos/session-bus.conf"
python3 scripts/m103-user-tree.py "$r/var/lib/zuno-user" "$out/user-after.json";cmp "$out/user-before.json" "$out/user-after.json"
chroot "$r" dpkg-query -W '-f=${binary:Package}\t${Version}\t${Architecture}\n' > "$out/packages.tsv"
sync;umount "$r";e2fsck -fn "$p";rm "$out/.fresh-r9"
sha256sum "$out/$disk" > "$out/image.sha256"
echo M110_R9_IMAGE_PATCHED "$arch"
