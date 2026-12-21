#!/bin/sh
set -eu
arch=$1;out=build/m10.10-complete-$arch;disk=rootfs.ext4;[ "$arch" != amd64 ] || disk=zunoos-m8-thinkpad-bios.img
L=$(losetup --find --show --partscan "$out/$disk");p=$L;[ "$arch" != amd64 ] || p=${L}p1
r=$(mktemp -d);trap 'mountpoint -q "$r" && umount "$r" || :;losetup -d "$L";rmdir "$r"' EXIT
mount "$p" "$r"
rm -f "$r/etc/resolv.conf";cp -L /etc/resolv.conf "$r/etc/resolv.conf"
chroot "$r" apt-get -o Acquire::Check-Valid-Until=false update
# Choose the lighter session-bus provider. Our own service starts both private buses.
chroot "$r" env DEBIAN_FRONTEND=noninteractive apt-get -o Acquire::Check-Valid-Until=false install -y --no-install-recommends dbus-x11
chroot "$r" apt-get purge -y dbus-user-session libpam-systemd procps libproc2-0
chroot "$r" apt-get clean;find "$r/var/lib/apt/lists" -mindepth 1 -delete
rm -f "$r/etc/resolv.conf";ln -s /run/systemd/resolve/stub-resolv.conf "$r/etc/resolv.conf"
chroot "$r" dpkg-query -W '-f=${binary:Package}\t${Version}\t${Architecture}\t${Installed-Size}\n' > "$out/closure-packages-after.tsv"
sync;umount "$r";e2fsck -fn "$p";echo M110_ACCESSIBILITY_DEPENDENCIES_TRIMMED "$arch"
