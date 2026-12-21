#!/bin/bash
set -euo pipefail
a=$1;D=build/m142-r2-$a;S=build/m142-r2-stage-$a
L=$(losetup --find --show --partscan "$S/stage.img");p=$L;[ "$a" != amd64 ]||p=${L}p1
r=$(mktemp -d)
cleanup(){ for x in "$r/dev/pts" "$r/dev" "$r/proc" "$r/sys" "$r";do mountpoint -q "$x"&&umount "$x"||:;done;losetup -d "$L";rmdir "$r";};trap cleanup EXIT
mount "$p" "$r";mount --bind /dev "$r/dev";mount --bind /dev/pts "$r/dev/pts";mount -t proc proc "$r/proc";mount --bind /sys "$r/sys"
test ! -e "$r/etc/initramfs-tools/scripts/init-bottom/01-zuno-m13"
install -m644 "$D/zuno-platform-fixes_0.14.2+qa2_$a.deb" "$r/tmp/zuno-platform-fixes.deb"
chroot "$r" dpkg --force-confnew -i /tmp/zuno-platform-fixes.deb
rm "$r/tmp/zuno-platform-fixes.deb"
chroot "$r" dpkg --audit
cmp "$r/etc/systemd/system/zuno-resume.service" config/hardware/zuno-resume-native.service
cmp "$r/etc/systemd/journald.conf.d/m9.conf" config/hardware/zuno-journal-budget.conf
cmp "$r/etc/sysctl.d/90-zuno-memory-budget.conf" config/hardware/zuno-memory-budget.conf
chroot "$r" modprobe --set-version 7.3.4-zuno-m12 --show-depends virtio_gpu > evidence/m14.2-r2/$a-gpu-resolution.txt
grep -q /updates/zuno/virtio-gpu.ko evidence/m14.2-r2/$a-gpu-resolution.txt
cmp "$r/boot/zuno-vmlinuz" "build/m12-k734r2-stage-$a/vmlinuz"
cmp "$r/usr/lib/zunoos/zuno-shell" "build/m12-k734r2-$a/original-zuno-shell"
cp "$r/boot/zuno-initrd" "$D/initrd.img"
I=/var/tmp/m142-r2-initrd-$a;test ! -e "$I";unmkinitramfs "$D/initrd.img" "$I"
test -z "$(find "$I" -name '*m13*')"
cmp "$(find "$I" -path '*/updates/zuno/virtio-gpu.ko' -type f)" "build/m13-gpu-r2-$a/virtio-gpu.ko"
if [ "$a" = amd64 ];then cmp "$(find "$I" -path '*/updates/zuno/lpc_ich.ko' -type f)" build/m13-lpc-r3-amd64/lpc_ich.ko;fi
chroot "$r" dpkg-query -W > "$S/packages.tsv"
sync -f "$r"
echo M14_NORMAL_INITRD_PREPARED "$a"
