#!/bin/sh
# Apply only the recovery payload to a disposable image copy, never a device.
set -eu
[ "$(uname -s)" = Linux ] && [ "$(id -u)" = 0 ] && [ "$#" = 3 ] || exit 64
image=$(realpath "$1");arch=$2;layout=$3
[ -f "$image" ] || exit 64
case "$arch" in amd64|arm64);;*)exit 64;;esac
case "$layout" in root|disk);;*)exit 64;;esac
repo=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
L=$(losetup --find --show --partscan "$image");part=$L
[ "$layout" != disk ] || part=${L}p1
root=$(mktemp -d)
cleanup(){ mountpoint -q "$root" && umount "$root" || :;losetup -d "$L" || :;rmdir "$root" || :;};trap cleanup EXIT
mount "$part" "$root"
[ "$(cat "$root/etc/zunoos-m8-diagnostic")" = experimental-test-media-only ]
for bin in zuno-controls zuno-wifi-recovery;do install -m755 "$repo/build/m8-$arch/$bin" "$root/usr/lib/zunoos/$bin";done
for name in menu collect save;do install -m755 "$repo/scripts/hardware-$name.sh" "$root/usr/lib/zunoos/hardware-$name";done
for name in zuno-wifi-sleep.service zuno-resume.service;do install -m644 "$repo/config/hardware/$name" "$root/etc/systemd/system/$name";done
mkdir -p "$root/etc/systemd/system/sleep.target.wants"
ln -sf ../zuno-wifi-sleep.service "$root/etc/systemd/system/sleep.target.wants/zuno-wifi-sleep.service"
systemd-analyze --root="$root" verify zuno-wifi-sleep.service zuno-resume.service zuno-wifi.service zuno-controls.service
for name in menu collect save;do cmp "$repo/scripts/hardware-$name.sh" "$root/usr/lib/zunoos/hardware-$name";done
for bin in zuno-controls zuno-wifi-recovery;do cmp "$repo/build/m8-$arch/$bin" "$root/usr/lib/zunoos/$bin";done
umount "$root"
e2fsck -fn "$part"
cleanup;trap - EXIT
sha256sum "$image"
echo RECOVERY_IMAGE_PATCH_VERIFIED
