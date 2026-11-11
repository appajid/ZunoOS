#!/bin/sh
# Repair the final initramfs in an offline development image inside the builder.
set -eu
[ "$(uname -s)" = Linux ] && [ "$(id -u)" = 0 ] || exit 1
[ "$#" = 1 ] || exit 2
out=$1
case "$out" in /var/tmp/zuno-m2fsck-amd64) ;; *) exit 2 ;; esac
repo=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
root=$(mktemp -d /var/tmp/zuno-root.initrd.XXXXXX)
cleanup() {
    mountpoint -q "$root/proc" && umount "$root/proc" || true
    mountpoint -q "$root/sys" && umount "$root/sys" || true
    mountpoint -q "$root/dev" && umount -R "$root/dev" || true
    mountpoint -q "$root" && umount "$root" || true
    rmdir "$root" 2>/dev/null || true
}
trap cleanup EXIT
mount -o loop "$out/rootfs.ext4" "$root"
mount -t proc proc "$root/proc"
mount -t sysfs sysfs "$root/sys"
mount --rbind /dev "$root/dev"
mount --make-rslave "$root/dev"
mkdir -p "$root/etc/initramfs-tools/conf.d"
cp "$repo/config/initramfs-root.conf" "$root/etc/initramfs-tools/conf.d/zuno-root"
rm -f "$root/etc/initramfs-tools/hooks/zuno-root-fsck"
chroot "$root" update-initramfs -u -k all
set -- "$root"/boot/initrd.img-*
[ "$#" = 1 ] && [ -f "$1" ] || exit 1
cp "$1" "$out/initrd.img"
chroot "$root" lsinitramfs "/boot/$(basename "$1")" > "$out/initramfs-files.txt"
for required in fsck logsave fsck.ext4; do
    grep -Eq "(^|/)$required\$" "$out/initramfs-files.txt" || exit 1
done
cleanup
trap - EXIT
e2fsck -fn "$out/rootfs.ext4"
(cd "$out" && sha256sum vmlinuz initrd.img rootfs.ext4 packages.tsv build.env > SHA256SUMS)
printf 'INITRAMFS_REPAIR_VERIFIED=%s\n' "$out"
