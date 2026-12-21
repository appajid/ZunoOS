#!/bin/bash
# This VM receives a new copy of the rescue disk and an expendable copy of the tested A root.
set -euo pipefail
export LC_ALL=C
trap 'echo FAILED_LINE_$LINENO' ERR
mount -t proc proc /proc
mount -t sysfs sysfs /sys
mountpoint -q /dev || mount -t devtmpfs dev /dev
modprobe loop
modprobe squashfs
test "$(cat /sys/block/vdb/serial)" = r3-@ARCH@
test "$(cat /sys/block/vdc/serial)" = r3-qualified
test "$(blkid -s LABEL -o value /dev/vdb3)" = C2ROOT
test "$(blkid -s LABEL -o value /dev/vdb4)" = C2PAYLOAD
test "$(blockdev --getsize64 /dev/vdc)" = @SIZE@
blockdev --setro /dev/vdc
echo '@ROOT@  /dev/vdc' | sha256sum -c -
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
part=${loop}p4
for i in {1..50}; do [ ! -b "$part" ] || break; sleep 0.1; done
test -b "$part"
lsblk -nb -o NAME,START,SIZE,PARTLABEL "$loop"
test "$(blkid -s PARTLABEL -o value "$part")" = ZUNO_ROOT_A
test "$(blockdev --getsize64 "$part")" = 1073741824
test "$(( $(cat /sys/class/block/"${part##*/}"/start) * 512 ))" = @OFFSET@
echo "@BASE@  $part" | sha256sum -c -
outside() {
    head -c @OFFSET@ "$image" | sha256sum
    tail -c +$((@OFFSET@+1073741824+1)) "$image" | sha256sum
}
outside >old-sectors
dd if=/dev/vdc of="$part" bs=4M conv=notrunc,fsync status=none
dd if=/dev/zero of="$part" bs=1M seek=@SIZE@ count=$((1073741824-@SIZE@)) oflag=seek_bytes iflag=count_bytes conv=notrunc,fsync status=none
echo "@FULL@  $part" | sha256sum -c -
mount -t squashfs -o ro "$part" proof
test "$(cat proof/usr/lib/zunoos/system-version)" = 1.3.10
test -s proof/etc/systemd/system/zuno-desktop-update@.service
echo '@WORKER@  proof/usr/lib/zunoos/zuno-update' | sha256sum -c -
umount proof
losetup -d "$loop"
sync
outside >new-sectors
cmp old-sectors new-sectors
echo OUTSIDE_A_VERIFIED
new=$(sha256sum "$image"|cut -c1-64)
test "$new" != '@OLD@'
printf '%s %s\n' '@ARCH@' "$new" >"$pin"
echo "R3_TEMPLATE=$new"
inventory >after
cmp before after
sha256sum before after
sync
umount payload root
e2fsck -fn /dev/vdb3
e2fsck -fn /dev/vdb4
echo R3_TEMPLATE_COMPLETE
