#!/bin/bash
# vdb is a new rescue copy, vdc a read-only source overlay, vdd a fresh trial child.
set -euo pipefail
export LC_ALL=C
trap 'echo FAILED_LINE_$LINENO' ERR
mount -t proc proc /proc
mount -t sysfs sysfs /sys
mountpoint -q /dev || mount -t devtmpfs dev /dev
modprobe loop
modprobe squashfs
test "$(cat /sys/block/vdb/serial)" = r4-@ARCH@
test "$(cat /sys/block/vdc/serial)" = r4-guard
test "$(blkid -s LABEL -o value /dev/vdb3)" = C2ROOT
test "$(blkid -s LABEL -o value /dev/vdb4)" = C2PAYLOAD
test "$(cat /sys/block/vdd/serial)" = r4-trial
blockdev --setro /dev/vdc
test "$(blkid -s LABEL -o value /dev/vdc3)" = ZUNOBOOT
test "$(blkid -s LABEL -o value /dev/vdd3)" = ZUNOBOOT
mkdir /run/assembly
cd /run/assembly
mkdir root payload proof
mount -t ext4 /dev/vdb3 root
mount -t ext4 /dev/vdb4 payload
pin=root/etc/zunoos/install-source.pin
image=payload/install-template.img
test "$(cat "$pin")" = '@ARCH@ @OLD@'
test -f "$image" && test ! -L "$image" && test -f "$pin" && test ! -L "$pin"
# Provisioning expands only the state area after the installer verifies this compact image.
size=$(stat -c %s "$image")
echo "TEMPLATE_BYTES=$size"
test "$size" = "$((2756*1024*1024))"
echo "@OLD@  $image" | sha256sum -c -
echo "@CMS@  $pin.cms" | sha256sum -c -
echo '@BINDER@  root/usr/bin/zuno-rescue' | sha256sum -c -
echo '@INIT@  root/boot/initrd.img' | sha256sum -c -
inventory() {
    find root payload -printf '%p %y %m %U %G %l\n' | sort
    find root payload -type f ! -path "$pin" ! -path "$image" -print0 | sort -z | xargs -0 sha256sum
}
inventory >before
loop=$(losetup -f --show -P "$image")
part=$loop'p3'
for i in {1..50}; do [ ! -b "$part" ] || break; sleep 0.1; done
test -b "$part"
test "$(blkid -s LABEL -o value "$part")" = ZUNOBOOT
test "$(blockdev --getsize64 "$part")" = 67108864
test "$(blockdev --getsize64 /dev/vdd3)" = 67108864
test "$(cat /sys/class/block/$(basename "$part")/start)" = 266240
echo "@FULL@  $loop"p4 | sha256sum -c -
outside() {
    head -c 136314880 "$image" | sha256sum
    tail -c +203423745 "$image" | sha256sum
}
outside >old-sectors
mkdir boot trial
mount -t ext2 -o ro,nosuid,nodev,noexec /dev/vdc3 proof
echo '@KERNEL@  proof/zuno-guard-kernel' | sha256sum -c -
echo '@IR@  proof/zuno-guard-initrd' | sha256sum -c -
echo '@CFG@  proof/grub/grub.cfg' | sha256sum -c -
mount -t ext2 "$part" boot
cp boot/grub/grubenv template.env
grub-editenv template.env list
test ! -e boot/zuno-guard-kernel && test ! -e boot/zuno-guard-initrd
sed -e 's|($sysroot)/boot/zuno-vmlinuz|($bootstate)/zuno-guard-kernel|' \
    -e 's|($sysroot)/boot/zuno-initrd|($bootstate)/zuno-guard-initrd|' boot/grub/grub.cfg > new.cfg
cmp new.cfg proof/grub/grub.cfg
if [ @ARCH@ = arm64 ]; then
    test -s boot/grub/arm64-efi/gzio.mod
    gzip -n -6 -c proof/zuno-guard-kernel >boot/zuno-guard-kernel
    gzip -dc boot/zuno-guard-kernel | cmp - proof/zuno-guard-kernel
    sed '/^linux /i insmod gzio' new.cfg >boot/grub/grub.cfg
else
    cp proof/zuno-guard-kernel boot/
    cp new.cfg boot/grub/grub.cfg
fi
cp proof/zuno-guard-initrd boot/
cmp boot/zuno-guard-initrd proof/zuno-guard-initrd
cmp boot/grub/grubenv template.env
sha256sum boot/zuno-guard-kernel boot/zuno-guard-initrd boot/grub/grub.cfg
stat -c 'R4_SIZE %s %n' boot/zuno-guard-kernel boot/zuno-guard-initrd
sync
df -k boot
umount proof boot
e2fsck -fn "$part"
# Transplant the exact boot filesystem into the expendable test child, retaining its two-slot state.
mount -t ext2 -o ro /dev/vdd3 trial
cp trial/grub/grubenv installed.env
grub-editenv installed.env list |grep -Fx 'ORDER=B A'
umount trial
dd if="$part" of=/dev/vdd3 bs=1M conv=fsync status=none
cmp "$part" /dev/vdd3
mount -t ext2 /dev/vdd3 trial
cp installed.env trial/grub/grubenv
cmp trial/grub/grubenv installed.env
sync
umount trial
echo R4_TRIAL_READY
losetup -d "$loop"
sync
outside >new-sectors
cmp old-sectors new-sectors
echo OUTSIDE_BOOT_VERIFIED
new=$(sha256sum "$image"|cut -c1-64)
test "$new" != '@OLD@'
printf '%s %s\n' '@ARCH@' "$new" >"$pin"
echo "R4_TEMPLATE=$new"
inventory >after
cmp before after
sha256sum before after
sync
umount payload root
e2fsck -fn /dev/vdb3
e2fsck -fn /dev/vdb4
echo R4_TEMPLATE_COMPLETE
