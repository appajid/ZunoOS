#!/bin/bash
set -euo pipefail
export LC_ALL=C
mount -t proc proc /proc
mount -t sysfs sysfs /sys
mountpoint -q /dev || mount -t devtmpfs dev /dev
mkdir /run/rebuild
mount -t tmpfs -o size=64m tmpfs /run/rebuild
cd /run/rebuild
test "$(cat /sys/block/vdb/serial)" = "binding-@ARCH@"
test "$(cat /sys/block/vdc/serial)" = binder-tar
test "$(blkid -s LABEL -o value /dev/vdb3)" = C2ROOT
test "$(blockdev --getro /dev/vdb3)" = 0
if findmnt -rn -S /dev/vdb3; then exit 20; fi
tar xf /dev/vdc zuno-rescue
echo '@HASH@  zuno-rescue' | sha256sum -c
mkdir root
mount -t ext4 /dev/vdb3 root
test "$(cut -d ' ' -f1 root/etc/zunoos/install-source.pin)" = @ARCH@
file=root/usr/bin/zuno-rescue
test -f "$file" && test ! -L "$file"
test "$(stat -c %u:%g:%a:%h "$file")" = 0:0:755:1
inventory(){
 (cd root
  find . -printf '%p %y %m %U %G %l\n' | sort
  find . -type f ! -path ./usr/bin/zuno-rescue -print0 | sort -z | xargs -0 sha256sum)
}
echo '@INIT@  root/boot/initrd.img' | sha256sum -c
inventory >before
sha256sum "$file"
if cmp -s "$file" zuno-rescue; then exit 21; fi
cat zuno-rescue >"$file"
cmp "$file" zuno-rescue
sha256sum "$file"
inventory >after
cmp before after
sha256sum before after
sync
umount root
e2fsck -fn /dev/vdb3
echo BINDER_ONLY_REBUILD_OK
