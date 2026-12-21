#!/bin/sh
set -eu
image=$(readlink -f build/m11-timer-amd64/root.qcow2)
[ "$image" = '/Volumes/Macintosh HD2/ZunoOS/build/m11-timer-amd64/root.qcow2' ]
[ ! -e /sys/block/nbd0/pid ];r=$(mktemp -d);connected=0
cleanup(){ mountpoint -q "$r" && umount "$r" || :;[ "$connected" = 0 ] || qemu-nbd --disconnect /dev/nbd0;rmdir "$r";};trap cleanup EXIT
qemu-nbd --format=qcow2 --cache=writeback --connect=/dev/nbd0 "$image";connected=1
for i in $(seq 1 100);do [ "$(blockdev --getsize64 /dev/nbd0)" != 4294967296 ] || break;sleep .1;done
[ "$(blockdev --getsize64 /dev/nbd0)" = 4294967296 ];[ "$(blockdev --getro /dev/nbd0)" = 0 ]
mount /dev/nbd0p1 "$r"
mkdir -p "$r/etc/systemd/system/zuno-notepad@.service.d"
install -m644 tests/m11/editor-timer.conf "$r/etc/systemd/system/zuno-notepad@.service.d/10-timer.conf"
install -m755 tests/m11/agent.sh "$r/usr/lib/zunoos/m11-test-agent"
systemd-analyze --root="$r" verify zuno-notepad@launch.service
sync -f "$r";umount "$r";e2fsck -fn /dev/nbd0p1
