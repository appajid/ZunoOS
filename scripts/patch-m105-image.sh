#!/bin/sh
# Only caller-created M10 regular-file clones, never physical devices.
set -eu
arch=$1;case "$arch" in arm64)disk=rootfs.ext4;;amd64)disk=zunoos-m8-thinkpad-bios.img;;*)exit 64;;esac
repo=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd);out="$repo/build/m10.5-release-$arch"
[ -f "$out/.fresh-m105-clone" ] && [ ! -L "$out/$disk" ] && [ -f "$out/$disk" ] && [ -f "$repo/build/m10.5-$arch/zuno-settings" ]
L=$(losetup --find --show --partscan "$out/$disk");part=$L;[ "$arch" != amd64 ] || part=${L}p1
root=$(mktemp -d);cleanup(){ mountpoint -q "$root" && umount "$root" || :;losetup -d "$L";rmdir "$root";};trap cleanup EXIT
mount "$part" "$root"
[ "$(cat "$root/etc/zunoos-m8-diagnostic")" = experimental-test-media-only ]
python3 "$repo/scripts/m103-user-tree.py" "$root/var/lib/zuno-user" "$out/user-tree-before-patch.json"
for f in usr/lib/zunoos/zuno-shell usr/lib/zunoos/zuno-picker usr/share/zuno/sample-bundle/zuno-settings;do install -m755 "$repo/build/m10.5-$arch/zuno-settings" "$root/$f";done
sha=$(sha256sum "$root/usr/share/zuno/sample-bundle/zuno-settings");sha=${sha%% *};sed -i "s/^sha256=.*/sha256=$sha/" "$root/usr/share/zuno/sample-bundle/manifest"
install -m755 "$repo/scripts/wayland-access-m104.sh" "$root/usr/lib/zunoos/wayland-access"
printf '[Service]\nTimeoutStartSec=150\n' > "$root/etc/systemd/system/zuno-session.service.d/m104-startup.conf"
# Preserve the entire personal directory from the verified M10.3 master.
python3 "$repo/scripts/m103-user-tree.py" "$root/var/lib/zuno-user" "$out/user-tree-after-patch.json"
cmp "$out/user-tree-before-patch.json" "$out/user-tree-after-patch.json"
printf "M105_USER_TREE_UNCHANGED arch=%s\n" "$arch"
sync;umount "$root";e2fsck -fn "$part"
cleanup;trap - EXIT
sha256sum "$out/$disk" > "$out/image.sha256"
rm "$out/.fresh-m105-clone"
printf 'M105_IMAGE_PATCHED %s\n' "$arch"
