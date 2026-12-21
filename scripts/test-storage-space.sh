#!/bin/sh
set -eu
# This ext4 destination has room for the factory image but cannot hold a desktop image.
test "$(cat /sys/block/vdb/serial)" = space-test
test "$(blockdev --getsize64 /dev/vdb)" = 3670016000
test -z "$(blkid /dev/vdb)"
mkfs.ext4 -q -m 0 /dev/vdb
mkdir /run/limited
mount /dev/vdb /run/limited
available=$(df -kP /run/limited | awk 'NR==2 {print $4}')
test "$available" -gt $((2788*1024)) && test "$available" -lt $((8932*1024))
read -r arch template_pin </etc/zunoos/install-source.pin
if timeout 20 script -qec "zuno-provision /payload/install-template.img /run/limited/unused.img $arch $template_pin --create-new-image --desktop-storage" /dev/null </dev/null >/run/preflight-front 2>&1; then exit 1; fi
grep -F 'Insufficient target filesystem space' /run/preflight-front
if grep -F 'Disk unlock:' /run/preflight-front; then exit 1; fi
if zuno-install install /payload/install-template.img /run/limited/unused.img "$arch" "$template_pin" --erase-new-virtual-disk --desktop-storage >/run/preflight-back 2>&1; then exit 1; fi
grep -F 'insufficient target filesystem space' /run/preflight-back
test ! -e /run/limited/unused.img && test ! -e /run/limited/unused.img.partial
umount /run/limited
echo STORAGE_SMALL_DESTINATION_REFUSED
