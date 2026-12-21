#!/bin/sh
# Apply a verified native payload to an existing package-verified development image.
set -eu
[ "$(uname -s)" = Linux ] && [ "$(id -u)" = 0 ] && [ "$#" = 3 ] || exit 64
base=$(realpath "$1");out=$2;arch=$3
case "$arch" in amd64) disk=zunoos-m8-thinkpad-bios.img;;arm64) disk=rootfs.ext4;;*)exit 2;;esac
repo=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
[ ! -e "$out" ] || exit 2
(cd "$base" && sha256sum -c SHA256SUMS)
mkdir -p "$out";out=$(realpath "$out")
cp --sparse=always "$base/$disk" "$out/$disk"
cp "$base/packages.tsv" "$base/build.env" "$out/"
cp "$base/SHA256SUMS" "$out/base-SHA256SUMS"
if [ "$arch" = arm64 ];then cp --sparse=always "$base/evidence.vfat" "$out/";cp "$base/vmlinuz" "$base/initrd.img" "$out/";fi
root=$(mktemp -d);loop=$(losetup --find --show --partscan "$out/$disk");part=$loop
[ "$arch" != amd64 ] || part=${loop}p1
cleanup(){ mountpoint -q "$root" && umount "$root" || :;losetup -d "$loop" || :;rmdir "$root" || :;}
trap cleanup EXIT
mount "$part" "$root"
for f in usr/lib/zunoos/zuno-shell usr/lib/zunoos/zuno-picker usr/share/zuno/sample-bundle/zuno-settings;do install -m755 "$repo/build/m8-$arch/zuno-settings" "$root/$f";done
sha=$(sha256sum "$root/usr/share/zuno/sample-bundle/zuno-settings");sha=${sha%% *};sed -i "s/^sha256=.*/sha256=$sha/" "$root/usr/share/zuno/sample-bundle/manifest"
install -m755 "$repo/build/m8-$arch/zuno-controls" "$root/usr/lib/zunoos/zuno-controls"
install -m755 "$repo/build/m8-$arch/zuno-keytrace" "$root/usr/lib/zunoos/zuno-keytrace"
if [ "$arch" = amd64 ];then install -m755 "$repo/scripts/windows-desktop.sh" "$root/usr/lib/zunoos/windows-desktop";cp "$repo/config/hardware/zuno-windows@.service" "$root/etc/systemd/system/";fi
for name in drm-wait collect menu save audio-test;do install -m755 "$repo/scripts/hardware-$name.sh" "$root/usr/lib/zunoos/hardware-$name";done
install -m755 "$repo/build/m8-$arch/zuno-wifi-recovery" "$root/usr/lib/zunoos/zuno-wifi-recovery"
cp "$repo/config/hardware/zuno-wifi-sleep.service" "$repo/config/hardware/zuno-resume.service" "$root/etc/systemd/system/"
mkdir -p "$root/etc/systemd/system/sleep.target.wants"
ln -sf ../zuno-wifi-sleep.service "$root/etc/systemd/system/sleep.target.wants/zuno-wifi-sleep.service"
umount "$root"
e2fsck -fn "$part"
cleanup;trap - EXIT
(cd "$repo" && find hardware-native controls wifi-recovery config/hardware -type f ! -path '*/target/*' -print0 | sort -z | xargs -0 sha256sum;sha256sum scripts/patch-desktop-image.sh scripts/build-m8-diagnostic.sh scripts/hardware-*.sh scripts/windows-desktop.sh) > "$out/source-inputs.sha256"
(cd "$out" && sha256sum "$disk" packages.tsv build.env source-inputs.sha256 > SHA256SUMS)
if [ "$arch" = arm64 ];then (cd "$out" && sha256sum evidence.vfat vmlinuz initrd.img >> SHA256SUMS);fi
printf 'DESKTOP_PAYLOAD_PATCH_VERIFIED arch=%s\n' "$arch"
