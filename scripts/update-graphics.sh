#!/bin/sh
# Constrained offline iteration on the two disposable M3 fixtures, never real disks.
set -eu
[ "$(uname -s)" = Linux ] && [ "$(id -u)" = 0 ] || exit 1
[ "$#" = 1 ] || exit 2
case "$1" in amd64|arm64) arch=$1 ;; *) exit 2 ;; esac
repo=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
out=/var/tmp/zuno-m3-$arch
[ -d "$out" ] && [ ! -L "$out" ] && [ -f "$repo/build/graphics-$arch/zuno-session" ] || exit 1
(cd "$out" && sha256sum -c SHA256SUMS)
root=$(mktemp -d /var/tmp/zuno-root.graphics.XXXXXX)
cleanup() {
    mountpoint -q "$root" && umount "$root" || true
    rmdir "$root" 2>/dev/null || true
}
trap cleanup EXIT
modprobe loop
mount -o loop "$out/rootfs.ext4" "$root"
install -m 755 "$repo/build/graphics-$arch/zuno-session" "$root/usr/bin/zuno-session"
install -m 644 "$repo/config/graphics/zuno-session.service" "$root/etc/systemd/system/zuno-session.service"
install -m 644 "$repo/config/graphics/weston.ini" "$root/etc/xdg/weston/weston.ini"
install -m 755 "$repo/scripts/graphics-evidence.sh" "$root/usr/lib/zunoos/boot-evidence"
mkdir -p "$root/etc/modules-load.d"
install -m 644 "$repo/config/graphics/modules.conf" "$root/etc/modules-load.d/zuno-graphics.conf"
mkdir -p "$root/etc/udev/rules.d"
install -m 644 "$repo/config/graphics/70-zuno-graphics.rules" "$root/etc/udev/rules.d/70-zuno-graphics.rules"
cmp "$repo/build/graphics-$arch/zuno-session" "$root/usr/bin/zuno-session"
cleanup
trap - EXIT
e2fsck -fn "$out/rootfs.ext4"
(cd "$out" && sha256sum vmlinuz initrd.img rootfs.ext4 packages.tsv build.env > SHA256SUMS)
printf 'GRAPHICS_UPDATE_OK arch=%s\n' "$arch"
