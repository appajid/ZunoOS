#!/bin/sh
set -eu
arch=$1;kind=$2;case "$kind" in wide)mode=1280x800;scale=1;;double)mode=2048x1536;scale=2;;unsupported)mode=800x600;scale=1;;*)exit 64;;esac
case "$arch" in arm64)disk=rootfs.ext4;;amd64)disk=zunoos-m8-thinkpad-bios.img;;*)exit 64;;esac
out=$(readlink -f "build/m10.10-release-display-$kind-$arch")
[ -f "$out/.fresh-display" ] && [ ! -L "$out/$disk" ]
L=$(losetup --find --show --partscan "$out/$disk");p=$L;[ "$arch" != amd64 ] || p=${L}p1
r=$(mktemp -d);trap 'mountpoint -q "$r" && umount "$r" || :;losetup -d "$L";rmdir "$r"' EXIT
mount "$p" "$r"
printf '\n[output]\nname=Virtual-1\nmode=%s\nscale=%s\n' "$mode" "$scale" >> "$r/etc/xdg/weston/weston.ini"
cp "$r/etc/xdg/weston/weston.ini" "$out/weston.ini"
sync;umount "$r";e2fsck -fn "$p";rm "$out/.fresh-display"
printf 'M110_DISPLAY_PREPARED %s %s\n' "$arch" "$kind"
