#!/bin/sh
set -eu
arch=$1;repo=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
L=$(losetup --find --show --partscan "$repo/build/m9-stage-$arch/stage.img");part=$L
[ "$arch" != amd64 ] || part=${L}p1
root=$(mktemp -d)
cleanup(){ for p in "$root/dev" "$root/proc" "$root/sys" "$root";do mountpoint -q "$p" && umount "$p" || :;done;losetup -d "$L";rmdir "$root";};trap cleanup EXIT
mount "$part" "$root";mount --bind /dev "$root/dev";mount -t proc proc "$root/proc";mount --bind /sys "$root/sys"
pkg="$repo/cache/m9/all/rauc-service_1.13-3+deb13u1_all.deb"
printf '75db92ff6ab4ad638da49ba0fe2284975ee77e813f85a4c31092c3a70521a171  %s\n' "$pkg" | sha256sum -c -
cp "$pkg" "$root/tmp/m9-rauc-service.deb"
chroot "$root" dpkg -i /tmp/m9-rauc-service.deb
rm "$root/tmp/m9-rauc-service.deb"
# Keep D-Bus activation; do not start an idle update daemon at every boot.
rm -f "$root/etc/systemd/system/multi-user.target.wants/rauc.service"
chroot "$root" dpkg-query -W '-f=${Package}\t${Version}\t${Architecture}\n' > "$repo/build/m9-stage-$arch/packages.tsv"
printf 'M9_DBUS_SERVICE_INSTALLED arch=%s\n' "$arch"
