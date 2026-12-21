#!/bin/bash
set -euo pipefail
export LC_ALL=C
trap 'echo FAILED_LINE_$LINENO' ERR
mount -t proc proc /proc
mount -t sysfs sysfs /sys
mountpoint -q /dev || mount -t devtmpfs dev /dev
test "$(cat /sys/block/vdb/serial)" = r5-@ARCH@
test "$(cat /sys/block/vdc/serial)" = r5-installer
blockdev --setro /dev/vdc
test "$(blkid -s LABEL -o value /dev/vdb3)" = C2ROOT
test "$(blkid -s LABEL -o value /dev/vdb4)" = C2PAYLOAD
mkdir /run/r5
cd /run/r5
mkdir root
mount -t ext4 /dev/vdb3 root
f=root/usr/bin/zuno-install
test -f "$f" && test ! -L "$f"
test "$(stat -c %s "$f")" = @OLD@
test "$(stat -c %h "$f")" = 1
echo '@BINDER@  root/usr/bin/zuno-rescue' | sha256sum -c -
echo '@CMS@  root/etc/zunoos/install-source.pin.cms' | sha256sum -c -
test "$(cat root/etc/zunoos/install-source.pin)" = '@ARCH@ @TEMPLATE@'
inventory() {
    find root -printf '%p %y %m %U %G %l\n' | sort
    find root -type f ! -path "$f" -print0 | sort -z | xargs -0 sha256sum
}
inventory >before
echo "R5_OLD=$(sha256sum "$f" | cut -d' ' -f1)"
head -c @SIZE@ /dev/vdc >"$f"
echo "@HASH@  $f" | sha256sum -c -
test "$(stat -c %s "$f")" = @SIZE@
test -x "$f"
inventory >after
cmp before after
sha256sum before after
sync
umount root
e2fsck -fn /dev/vdb3
e2fsck -fn /dev/vdb4
echo R5_ASSEMBLY_COMPLETE
