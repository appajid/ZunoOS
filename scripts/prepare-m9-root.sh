#!/bin/sh
# Root prep is restricted to task-created loop image copies in the disposable builder.
set -eu
[ "$(uname -s)" = Linux ] && [ "$(id -u)" = 0 ] || exit 64
arch=$1;case "$arch" in amd64|arm64);;*)exit 64;;esac
repo=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
image="$repo/build/m9-stage-$arch/stage.img"
L=$(losetup --find --show --partscan "$image");part=$L
[ "$arch" != amd64 ] || part=${L}p1
root=$(mktemp -d)
cleanup(){ for p in "$root/dev/pts" "$root/dev" "$root/proc" "$root/sys" "$root";do mountpoint -q "$p" && umount "$p" || :;done;losetup -d "$L" || :;rmdir "$root" || :;};trap cleanup EXIT
mount "$part" "$root"
[ "$(cat "$root/etc/zunoos-m8-diagnostic")" = experimental-test-media-only ]
mount --bind /dev "$root/dev";mount --bind /dev/pts "$root/dev/pts";mount -t proc proc "$root/proc";mount --bind /sys "$root/sys"
printf '#!/bin/sh\nexit 101\n' > "$root/usr/sbin/policy-rc.d";chmod 755 "$root/usr/sbin/policy-rc.d"
rm -f "$root/etc/resolv.conf";cp /etc/resolv.conf "$root/etc/resolv.conf"
rm -f "$root/etc/apt/sources.list.d/"*.sources "$root/etc/apt/sources.list.d/"*.list
cp "$repo/config/builder.sources.list" "$root/etc/apt/sources.list"
chroot "$root" apt-get -o Acquire::Check-Valid-Until=false update
bootpkg=grub-efi-arm64-bin
[ "$arch" != amd64 ] || bootpkg=grub-pc-bin
chroot "$root" env DEBIAN_FRONTEND=noninteractive apt-get -o Acquire::Check-Valid-Until=false install -y --no-install-recommends rauc rauc-service cryptsetup-bin grub2-common "$bootpkg"
if [ "$arch" = amd64 ];then chroot "$root" env DEBIAN_FRONTEND=noninteractive apt-get purge -y wine64 libwine:amd64;rm -rf "$root/usr/share/zunoos/windows";fi
mkdir -p "$repo/cache/m9/$arch"
cp "$root/var/cache/apt/archives/"*.deb "$repo/cache/m9/$arch/" 2>/dev/null || :
chroot "$root" apt-get clean
find "$root/var/lib/apt/lists" -mindepth 1 -delete
chroot "$root" dpkg-query -W '-f=${Package}\t${Version}\t${Architecture}\n' > "$repo/build/m9-stage-$arch/packages.tsv"
rm -f "$root/etc/resolv.conf";ln -s /run/systemd/resolve/stub-resolv.conf "$root/etc/resolv.conf"
# Enable squashfs and local test-bundle transport in the per-slot initramfs.
printf '\nsquashfs\n9p\n9pnet_virtio\n' >> "$root/etc/initramfs-tools/modules"
chroot "$root" update-initramfs -u -k all
kernel=$(find "$root/boot" -maxdepth 1 -name 'vmlinuz-*' | head -n1);initrd=$(find "$root/boot" -maxdepth 1 -name 'initrd.img-*' | head -n1)
ln -f "$kernel" "$root/boot/zuno-vmlinuz";ln -f "$initrd" "$root/boot/zuno-initrd"
# Development fixture identity; unique installation provisioning belongs to M12.
printf '82f78ffb97d743758c11111111111111\n' > "$root/etc/machine-id"
printf 'disposable-qemu-storage-only\n' > "$root/etc/zunoos-m9"
# M8 measurements/menu are retained in their own accepted image, not started here.
rm -f "$root/etc/systemd/system/multi-user.target.wants/zuno-hardware-collect.service" "$root/etc/systemd/system/multi-user.target.wants/zuno-hardware-menu.service"
mkdir -p "$root/state" "$root/boot-state" "$root/efi" "$root/etc/rauc"
cat > "$root/etc/rauc/system.conf" <<EOF
[system]
mountprefix=/run/rauc
compatible=zunoos-m9-$arch
bootloader=grub
grubenv=/boot-state/grub/grubenv
data-directory=/state/rauc
bundle-formats=verity
[keyring]
path=/etc/rauc/keyring.pem
[slot.rootfs.0]
device=/dev/disk/by-partlabel/ZUNO_ROOT_A
type=raw
bootname=A
[slot.rootfs.1]
device=/dev/disk/by-partlabel/ZUNO_ROOT_B
type=raw
bootname=B
EOF
cat > "$root/etc/fstab" <<'EOF'
/dev/root / squashfs ro 0 0
LABEL=ZUNOBOOT /boot-state ext2 rw,noatime 0 0
LABEL=ZUNOSTATE /state ext4 rw,noatime 0 0
tmpfs /var/log tmpfs mode=0755,nosuid,nodev,size=64M 0 0
tmpfs /var/cache tmpfs mode=0755,nosuid,nodev,size=64M 0 0
tmpfs /var/tmp tmpfs mode=1777,nosuid,nodev,size=32M 0 0
/state/zuno-user /var/lib/zuno-user none bind 0 0
/state/zuno-app /var/lib/zuno-app none bind 0 0
/state/zuno-documents /var/lib/zuno-documents none bind 0 0
/state/apps /opt/zuno none bind 0 0
/state/systemd /var/lib/systemd none bind 0 0
m9bundles /state/inbox 9p ro,trans=virtio,version=9p2000.L,nosuid,nodev,noexec,x-systemd.mount-timeout=15 0 0
EOF
for p in var/lib/zuno-user var/lib/zuno-app var/lib/zuno-documents opt/zuno var/lib/systemd;do mkdir -p "$root/$p";done
sh "$repo/packaging/dpkg-backup/install.sh" "$root"
# Copy initial app/user state into the separate writable state filesystem later.
tar -C "$root" -cf "$repo/build/m9-stage-$arch/initial-state.tar" var/lib/zuno-user var/lib/zuno-app var/lib/zuno-documents opt/zuno var/lib/systemd
for unit in grub-common.service grub-initrd-fallback.service;do ln -sf /dev/null "$root/etc/systemd/system/$unit";done
# Stop apt metadata/config work here; final keys/controller are injected after compilation.
printf 'M9_ROOT_PREPARED arch=%s\n' "$arch"
