#!/bin/sh
# Refresh the bounded diagnostic helper in an unaccepted, checksum-verified candidate.
set -eu
[ "$(uname -s)" = Linux ] && [ "$(id -u)" = 0 ] && [ "$#" = 2 ] || exit 64
out=$(realpath "$1");arch=$2;repo=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
case "$arch" in amd64)disk=zunoos-m8-thinkpad-bios.img;;arm64)disk=rootfs.ext4;;*)exit 2;;esac
(cd "$out" && sha256sum -c SHA256SUMS)
cp "$out/SHA256SUMS" "$out/pre-keytrace-SHA256SUMS"
L=$(losetup --find --show --partscan "$out/$disk");root=$(mktemp -d);part=$L
[ "$arch" != amd64 ] || part=${L}p1
cleanup(){ mountpoint -q "$root" && umount "$root" || :;losetup -d "$L" || :;rmdir "$root" || :;};trap cleanup EXIT
mount "$part" "$root"
install -m755 "$repo/build/m8-$arch/zuno-keytrace" "$root/usr/lib/zunoos/zuno-keytrace"
umount "$root";e2fsck -fn "$part";cleanup;trap - EXIT
(cd "$repo" && find hardware-native controls config/hardware -type f ! -path '*/target/*' -print0 | sort -z | xargs -0 sha256sum;sha256sum scripts/patch-desktop-image.sh scripts/refresh-keytrace-image.sh scripts/build-m8-diagnostic.sh scripts/hardware-*.sh scripts/windows-desktop.sh) > "$out/source-inputs.sha256"
(cd "$out" && sha256sum "$disk" packages.tsv build.env source-inputs.sha256 > SHA256SUMS)
if [ "$arch" = arm64 ];then (cd "$out" && sha256sum evidence.vfat vmlinuz initrd.img >> SHA256SUMS);fi
printf 'KEYTRACE_IMAGE_REFRESH_VERIFIED arch=%s\n' "$arch"
