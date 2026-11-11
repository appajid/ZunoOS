#!/bin/sh
# Run as root inside the disposable Debian Linux builder, never on the host OS.
set -eu
[ "$(uname -s)" = Linux ] || { echo 'requires Debian Linux' >&2; exit 1; }
[ "$(id -u)" = 0 ] || { echo 'requires root inside disposable builder' >&2; exit 1; }
case "${1:-}" in amd64|arm64) arch=$1 ;; *) echo 'usage: build-rootfs.sh <amd64|arm64> <new-output-directory>' >&2; exit 2 ;; esac
[ "$#" = 2 ] || exit 2
for tool in mmdebstrap mkfs.ext4 findmnt arch-test; do
  command -v "$tool" >/dev/null 2>&1 || { echo "missing builder prerequisite: $tool" >&2; exit 1; }
done
repo=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
. "$repo/config/build.env"
export SOURCE_DATE_EPOCH LC_ALL=C TZ=UTC
out=$2
[ ! -e "$out" ] || { echo 'output already exists; choose a fresh directory' >&2; exit 1; }
mkdir -p "$out"
out=$(CDPATH= cd -- "$out" && pwd)
root=$(mktemp -d /var/tmp/nova-root.XXXXXX)
cleanup() { sh "$repo/scripts/cleanup-root.sh" "$root"; }
trap cleanup EXIT
trap 'exit 129' HUP
trap 'exit 130' INT
trap 'exit 143' TERM
mmdebstrap --mode=root --variant=minbase --architectures="$arch" \
  --components="$NOVA_COMPONENTS" \
  --aptopt='Acquire::Check-Valid-Until "false"' \
  --include="systemd-sysv,dbus,linux-image-$arch,initramfs-tools,kmod,ca-certificates" \
  "$NOVA_SUITE" "$root" "https://snapshot.debian.org/archive/debian/$NOVA_SNAPSHOT/"
printf 'novaos\n' > "$root/etc/hostname"
printf '127.0.0.1 localhost\n127.0.1.1 novaos\n' > "$root/etc/hosts"
printf 'NAME=NovaOS\nID=novaos\nID_LIKE=debian\nVERSION_ID=0.1.0\nPRETTY_NAME="NovaOS console prototype"\n' > "$root/etc/os-release"
printf '/dev/vda / ext4 defaults 0 1\n' > "$root/etc/fstab"
cp "$repo/config/build.env" "$root/etc/novaos-build.env"
mkdir -p "$root/usr/lib/novaos" "$root/etc/systemd/system/multi-user.target.wants"
cp "$repo/scripts/boot-evidence.sh" "$root/usr/lib/novaos/boot-evidence"
chmod 755 "$root/usr/lib/novaos/boot-evidence"
cp "$repo/config/novaos-boot-evidence.service" "$root/etc/systemd/system/"
ln -s ../novaos-boot-evidence.service "$root/etc/systemd/system/multi-user.target.wants/novaos-boot-evidence.service"
ln -s /dev/null "$root/etc/systemd/system/systemd-firstboot.service"
# The first prototype deliberately has no passwordless root login or inbound service.
# Boot evidence is printed to the serial console. Interactive provisioning is later work.
chroot "$root" passwd -l root
truncate -s 0 "$root/etc/machine-id"
rm -f "$root/var/lib/dbus/machine-id"
chroot "$root" dpkg-query -W '-f=${binary:Package}\t${Version}\t${Architecture}\n' > "$out/packages.tsv"
cp "$repo/config/build.env" "$out/build.env"
set -- "$root"/boot/vmlinuz-*
[ "$#" = 1 ] && [ -f "$1" ] || { echo 'expected one kernel' >&2; exit 1; }
cp "$1" "$out/vmlinuz"
set -- "$root"/boot/initrd.img-*
[ "$#" = 1 ] && [ -f "$1" ] || { echo 'expected one initramfs' >&2; exit 1; }
cp "$1" "$out/initrd.img"
find "$root" -xdev -exec touch -h -d "@$SOURCE_DATE_EPOCH" {} +
truncate -s "${NOVA_IMAGE_MIB}M" "$out/rootfs.ext4"
mkfs.ext4 -q -F -L novaos-root -d "$root" "$out/rootfs.ext4"
(cd "$out" && sha256sum vmlinuz initrd.img rootfs.ext4 packages.tsv build.env > SHA256SUMS)
cleanup
trap - EXIT HUP INT TERM
printf 'BUILD_OK arch=%s output=%s\n' "$arch" "$out"

