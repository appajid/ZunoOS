#!/bin/sh
set -eu
arch=$1;kind=$2
case "$kind" in canonical)out=build/m10.10-minimal-$arch;disk=rootfs.ext4;[ "$arch" != amd64 ] || disk=zunoos-m8-thinkpad-bios.img;[ -f "$out/.fresh-minimal" ];;ab)out=build/m10-ab2-stage-$arch;disk=stage.img;[ -f "$out/initial-state.tar" ];;*)exit 64;;esac
exec 9>"/run/lock/zuno-minimal-$arch-$kind.lock";flock -n 9
L=$(losetup --find --show --partscan "$out/$disk");p=$L;[ "$arch" != amd64 ] || p=${L}p1
r=$(mktemp -d);cleanup(){ for x in "$r/dev/pts" "$r/dev" "$r/proc" "$r/sys" "$r";do mountpoint -q "$x" && umount "$x" || :;done;losetup -d "$L";rmdir "$r";};trap cleanup EXIT
mount "$p" "$r";mount --bind /dev "$r/dev";mount --bind /dev/pts "$r/dev/pts";mount -t proc proc "$r/proc";mount --bind /sys "$r/sys"
# No network/dependency resolver needed: all shared libraries were already installed.
chroot "$r" dpkg --remove at-spi2-core gsettings-desktop-schemas dconf-gsettings-backend dconf-service procps libproc2-0 libdconf1 dbus-x11
cp "build/m10.10-final-$arch/zuno-atspi-registry.deb" "$r/tmp/zuno-atspi-registry.deb"
chroot "$r" dpkg --install /tmp/zuno-atspi-registry.deb
rm "$r/tmp/zuno-atspi-registry.deb"
install -m644 evidence/m10-closure/frozen-config/org.a11y.Bus.service "$r/usr/share/dbus-1/services/"
install -m755 tests/m10.10/agent.sh "$r/usr/lib/zunoos/m110-test-agent"
chroot "$r" dpkg --audit
# Package installed size and actual file hashes are retained independently.
chroot "$r" dpkg-query -W '-f=${binary:Package}\t${Version}\t${Architecture}\t${Installed-Size}\t${db:Status-Status}\n' > "$out/minimal-packages-all.tsv"
awk -F '\t' '$5=="installed"{print $1"\t"$2"\t"$3"\t"$4}' "$out/minimal-packages-all.tsv" > "$out/closure-packages-after.tsv"
chroot "$r" /usr/bin/zuno-app-runtime verify
# Complete the immutable root's loader-cache housekeeping before signing it.
chroot "$r" /sbin/ldconfig -X
chroot "$r" /usr/lib/systemd/systemd-update-done
stat "$r/usr" "$r/etc/.updated" "$r/var/.updated" > "$out/cache-readiness.txt"
umount "$r/dev/pts" "$r/dev" "$r/proc" "$r/sys"
sync;umount "$r";e2fsck -fn "$p"
[ "$kind" != canonical ] || rm "$out/.fresh-minimal"
echo M110_MINIMAL_ROOT_READY "$arch" "$kind"
