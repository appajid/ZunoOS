#!/bin/sh
set -eu
arch=$1;case "$arch" in arm64)disk=rootfs.ext4;;amd64)disk=zunoos-m8-thinkpad-bios.img;;*)exit 64;;esac
out=$(readlink -f "build/m10.10-r8-$arch");[ -f "$out/.fresh-compose-key" ]
L=$(losetup --find --show --partscan "$out/$disk");p=$L;[ "$arch" != amd64 ] || p=${L}p1
r=$(mktemp -d);trap 'mountpoint -q "$r" && umount "$r" || :;losetup -d "$L";rmdir "$r"' EXIT
mount "$p" "$r"
! grep -q '^\[keyboard\]' "$r/etc/xdg/weston/weston.ini"
printf '\n[keyboard]\nkeymap_options=compose:ralt\n' >> "$r/etc/xdg/weston/weston.ini"
cp "$r/etc/xdg/weston/weston.ini" "$out/weston.ini"
# Mark this as a desktop qualification fixture; the hardware menu is masked.
printf 'ZunoOS desktop qualification fixture. Synthetic test credentials only.\n' > "$r/etc/issue"
sync;umount "$r";e2fsck -fn "$p";rm "$out/.fresh-compose-key"
sha256sum "$out/$disk" > "$out/image.sha256"
echo M110_COMPOSE_KEY_CONFIGURED "$arch"
