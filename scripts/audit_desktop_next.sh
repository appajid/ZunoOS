#!/bin/sh
set -eu
[ "$(uname -s)" = Linux ] && [ "$(id -u)" = 0 ] && [ "$#" = 2 ] || exit 64
out=$(realpath "$1");arch=$2;repo=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
case "$arch" in amd64)disk=zunoos-m8-thinkpad-bios.img;;arm64)disk=rootfs.ext4;;*)exit 2;;esac
(cd "$out" && sha256sum -c SHA256SUMS)
(cd "$repo" && sha256sum -c "$out/source-inputs.sha256")
L=$(losetup --find --show --partscan --read-only "$out/$disk");root=$(mktemp -d);part=$L
[ "$arch" != amd64 ] || part=${L}p1
cleanup(){ mountpoint -q "$root" && umount "$root" || :;losetup -d "$L" || :;rmdir "$root" || :;};trap cleanup EXIT
e2fsck -fn "$part"
if [ "$arch" = amd64 ];then fsck.vfat -n ${L}p2;else fsck.vfat -n "$out/evidence.vfat";fi
mount -o ro,noload "$part" "$root"
for f in usr/lib/zunoos/zuno-shell usr/lib/zunoos/zuno-picker usr/share/zuno/sample-bundle/zuno-settings;do cmp "$repo/build/m8-$arch/zuno-settings" "$root/$f";done
cmp "$repo/build/m8-$arch/zuno-wifi-recovery" "$root/usr/lib/zunoos/zuno-wifi-recovery"
cmp "$repo/build/m8-$arch/zuno-controls" "$root/usr/lib/zunoos/zuno-controls"
cmp "$repo/build/m8-$arch/zuno-keytrace" "$root/usr/lib/zunoos/zuno-keytrace"
for name in collect menu save audio-test;do cmp "$repo/scripts/hardware-$name.sh" "$root/usr/lib/zunoos/hardware-$name";done
test "$(stat -c '%a:%u' "$root/var/lib/zuno-user")" = 700:996
awk -F: '$1=="root" {if($2!~/^[!*]/)exit 1;print "ROOT_ACCOUNT_LOCKED"}' "$root/etc/shadow"
chroot "$root" sha256sum /usr/lib/firmware/regulatory.db /usr/lib/firmware/regulatory.db.p7s
chroot "$root" dpkg-query -W '-f=${Package} ${Version} ${Architecture}\n' wireless-regdb
systemd-analyze --root="$root" verify zuno-controls.socket zuno-controls.service zuno-wifi.service zuno-wifi-sleep.service zuno-resume.service zuno-session.service
if [ "$arch" = amd64 ];then cmp "$repo/scripts/windows-desktop.sh" "$root/usr/lib/zunoos/windows-desktop";chroot "$root" sha256sum /usr/share/zunoos/windows/7z2606-x64.exe;fi
printf 'ROOT_USAGE\n';df -k "$root"
cleanup;trap - EXIT
printf 'DESKTOP_NEXT_READ_ONLY_AUDIT_PASSED arch=%s\n' "$arch"
