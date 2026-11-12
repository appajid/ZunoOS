#!/bin/sh
# Run as root inside the disposable Debian Linux builder, never on the host OS.
set -eu
[ "$(uname -s)" = Linux ] || { echo 'requires Debian Linux' >&2; exit 1; }
[ "$(id -u)" = 0 ] || { echo 'requires root inside disposable builder' >&2; exit 1; }
case "${1:-}" in amd64|arm64) arch=$1 ;; *) echo 'usage: build-rootfs.sh <amd64|arm64> <new-output-directory>' >&2; exit 2 ;; esac
[ "$#" = 2 ] || [ "$#" = 3 ] || exit 2
profile=${3:-console}
case "$profile" in console|graphics|native|application|desktop) ;; *) echo 'unknown profile' >&2; exit 2 ;; esac
for tool in mmdebstrap mkfs.ext4 findmnt arch-test; do
  command -v "$tool" >/dev/null 2>&1 || { echo "missing builder prerequisite: $tool" >&2; exit 1; }
done
repo=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
. "$repo/config/build.env"
export SOURCE_DATE_EPOCH LC_ALL=C TZ=UTC
extras=
if [ "$profile" != console ]; then
    [ -f "$repo/build/graphics-$arch/zuno-session" ] || { echo 'build the native graphics binary first' >&2; exit 1; }
    extras=,weston,seatd,libcairo2,fonts-dejavu-core,sysvinit-utils
fi
out=$2
[ ! -e "$out" ] || { echo 'output already exists; choose a fresh directory' >&2; exit 1; }
mkdir -p "$out"
out=$(CDPATH= cd -- "$out" && pwd)
root=$(mktemp -d /var/tmp/zuno-root.XXXXXX)
cleanup() { sh "$repo/scripts/cleanup-root.sh" "$root"; }
trap cleanup EXIT
trap 'exit 129' HUP
trap 'exit 130' INT
trap 'exit 143' TERM
mmdebstrap --mode=root --variant=minbase --architectures="$arch" \
  --components="$ZUNO_COMPONENTS" \
  --aptopt='Acquire::Check-Valid-Until "false"' \
  --include="systemd-sysv,dbus,linux-image-$arch,initramfs-tools,kmod,ca-certificates,e2fsprogs$extras" \
  "$ZUNO_SUITE" "$root" "https://snapshot.debian.org/archive/debian/$ZUNO_SNAPSHOT/"
printf 'zunoos\n' > "$root/etc/hostname"
printf '127.0.0.1 localhost\n127.0.1.1 zunoos\n' > "$root/etc/hosts"
printf 'NAME=ZunoOS\nID=zunoos\nID_LIKE=debian\nVERSION_ID=0.1.0\nPRETTY_NAME="ZunoOS console prototype"\n' > "$root/etc/os-release"
mkdir -p "$root/usr/share/zunoos/branding"
cp "$repo"/assets/branding/original/*.svg "$root/usr/share/zunoos/branding/"
printf 'ZunoOS console prototype \\n \\l\n' > "$root/etc/issue"
cp "$root/etc/issue" "$root/etc/issue.net"
printf '/dev/vda / ext4 defaults 0 1\n' > "$root/etc/fstab"
cp "$repo/config/build.env" "$root/etc/zunoos-build.env"
mkdir -p "$root/usr/lib/zunoos" "$root/etc/systemd/system/timers.target.wants"
cp "$repo/scripts/boot-evidence.sh" "$root/usr/lib/zunoos/boot-evidence"
chmod 755 "$root/usr/lib/zunoos/boot-evidence"
cp "$repo/config/zunoos-boot-evidence.service" "$root/etc/systemd/system/"
cp "$repo/config/zunoos-boot-evidence.timer" "$root/etc/systemd/system/"
ln -s ../zunoos-boot-evidence.timer "$root/etc/systemd/system/timers.target.wants/zunoos-boot-evidence.timer"
ln -s /usr/lib/systemd/system/multi-user.target "$root/etc/systemd/system/default.target"
ln -s /dev/null "$root/etc/systemd/system/systemd-firstboot.service"
# The first prototype deliberately has no passwordless root login or inbound service.
# Boot evidence is printed to the serial console. Interactive provisioning is later work.
chroot "$root" passwd -l root
if [ "$profile" != console ]; then
    chroot "$root" useradd --system --create-home --user-group --groups video --shell /usr/sbin/nologin zuno
    install -m 755 "$repo/build/graphics-$arch/zuno-session" "$root/usr/bin/zuno-session"
    cp "$repo/assets/branding/zunoos-symbol-preview.png" "$root/usr/share/zunoos/branding/symbol.png"
    mkdir -p "$root/etc/xdg/weston"
    mkdir -p "$root/etc/modules-load.d"
    cp "$repo/config/graphics/modules.conf" "$root/etc/modules-load.d/zuno-graphics.conf"
    mkdir -p "$root/etc/udev/rules.d"
    cp "$repo/config/graphics/70-zuno-graphics.rules" "$root/etc/udev/rules.d/"
    cp "$repo/config/graphics/weston.ini" "$root/etc/xdg/weston/"
    cp "$repo/config/graphics/zuno-session.service" "$root/etc/systemd/system/"
    mkdir -p "$root/etc/systemd/system/multi-user.target.wants"
    ln -s ../zuno-session.service "$root/etc/systemd/system/multi-user.target.wants/zuno-session.service"
    # This is an explicit local preview account, not an authenticated desktop login.
    ln -sf /dev/null "$root/etc/systemd/system/getty@tty1.service"
    ln -sf /usr/lib/systemd/system/seatd.service "$root/etc/systemd/system/multi-user.target.wants/seatd.service"
    cp "$repo/scripts/graphics-evidence.sh" "$root/usr/lib/zunoos/boot-evidence"
    printf 'ZunoOS graphics preview \\n \\l\n' > "$root/etc/issue"
    cp "$root/etc/issue" "$root/etc/issue.net"
    sed -i 's/ZunoOS console prototype/ZunoOS graphics preview/' "$root/etc/os-release"
fi
if [ "$profile" = native ] || [ "$profile" = application ] || [ "$profile" = desktop ]; then
    chroot "$root" useradd --system --user-group --no-create-home --shell /usr/sbin/nologin zuno-platform
    chroot "$root" useradd --system --user-group --no-create-home --shell /usr/sbin/nologin zuno-denied
    install -m 755 "$repo/build/m4-$arch/zuno-settings" "$root/usr/bin/zuno-settings"
    install -m 755 "$repo/build/m4-$arch/zuno-platform" "$root/usr/bin/zuno-platform"
    install -m 755 "$repo/build/m4-$arch/ipc-check" "$root/usr/lib/zunoos/ipc-check"
    rm "$root/usr/bin/zuno-session"
    mkdir -p "$root/etc/dbus-1/system.d" "$root/etc/systemd/system/zuno-session.service.d"
    cp "$repo/config/platform/org.zunoos.Platform1.conf" "$root/etc/dbus-1/system.d/"
    cp "$repo/config/platform/zuno-platform.service" "$root/etc/systemd/system/"
    ln -s ../zuno-platform.service "$root/etc/systemd/system/multi-user.target.wants/zuno-platform.service"
    printf '[Unit]\nWants=zuno-platform.service\nAfter=zuno-platform.service\n' > "$root/etc/systemd/system/zuno-session.service.d/platform.conf"
    sed -i 's@/usr/bin/zuno-session@/usr/bin/zuno-settings@' "$root/etc/xdg/weston/weston.ini"
    cp "$repo/scripts/native-evidence.sh" "$root/usr/lib/zunoos/boot-evidence"
    sed -i 's/graphics preview/native IPC preview/' "$root/etc/os-release" "$root/etc/issue" "$root/etc/issue.net"
fi
if [ "$profile" = application ] || [ "$profile" = desktop ]; then
    sh "$repo/scripts/install-m5.sh" "$repo" "$root" "$arch"
fi
if [ "$profile" = desktop ]; then
    sh "$repo/scripts/install-m6.sh" "$repo" "$root" "$arch"
fi
truncate -s 0 "$root/etc/machine-id"
rm -f "$root/var/lib/dbus/machine-id"
# Regenerate after fstab exists: the initial kernel-install hook runs before
# image configuration and can omit the root filesystem checker.
mkdir -p "$root/etc/initramfs-tools/conf.d"
cp "$repo/config/initramfs-root.conf" "$root/etc/initramfs-tools/conf.d/zuno-root"
chroot "$root" update-initramfs -u -k all
chroot "$root" dpkg-query -W '-f=${binary:Package}\t${Version}\t${Architecture}\n' > "$out/packages.tsv"
cp "$repo/config/build.env" "$out/build.env"
printf 'ZUNO_PROFILE=%s\n' "$profile" >> "$out/build.env"
set -- "$root"/boot/vmlinuz-*
[ "$#" = 1 ] && [ -f "$1" ] || { echo 'expected one kernel' >&2; exit 1; }
cp "$1" "$out/vmlinuz"
set -- "$root"/boot/initrd.img-*
[ "$#" = 1 ] && [ -f "$1" ] || { echo 'expected one initramfs' >&2; exit 1; }
cp "$1" "$out/initrd.img"
chroot "$root" lsinitramfs "/boot/$(basename "$1")" > "$out/initramfs-files.txt"
grep -Eq '(^|/)logsave$' "$out/initramfs-files.txt" || { echo 'initramfs lacks logsave' >&2; exit 1; }
grep -Eq '(^|/)fsck$' "$out/initramfs-files.txt" || { echo 'initramfs lacks fsck' >&2; exit 1; }
grep -Eq '(^|/)(fsck.ext4|e2fsck)$' "$out/initramfs-files.txt" || { echo 'initramfs lacks ext4 checker' >&2; exit 1; }
find "$root" -xdev -exec touch -h -d "@$SOURCE_DATE_EPOCH" {} +
truncate -s "${ZUNO_IMAGE_MIB}M" "$out/rootfs.ext4"
mkfs.ext4 -q -F -L zunoos-root -d "$root" "$out/rootfs.ext4"
(cd "$out" && sha256sum vmlinuz initrd.img rootfs.ext4 packages.tsv build.env > SHA256SUMS)
cleanup
trap - EXIT HUP INT TERM
printf 'BUILD_OK arch=%s output=%s\n' "$arch" "$out"

