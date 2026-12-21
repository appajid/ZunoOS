#!/bin/sh
set -eu
trap 'r=$?;echo SPACE_EXIT=$r;sync;mount -o remount,ro /||:;poweroff -f' EXIT
mount -t proc proc /proc
mount -t sysfs sysfs /sys
mount -t devtmpfs devtmpfs /dev
mount -t tmpfs -o size=96M,mode=755 tmpfs /run
mkdir -p '/Volumes/Macintosh HD2/ZunoOS'
mount -t 9p -o trans=virtio,version=9p2000.L m12storage '/Volumes/Macintosh HD2/ZunoOS'
a=$(cat /etc/space-arch);mode=$(cat /etc/space-mode);d="/Volumes/Macintosh HD2/ZunoOS/build/a32space-r1-$a";source=$d/install-template.img
hash=$(cut -d' ' -f1 "$d/base-image.sha256")
printf '%s %s\n' "$a" "$hash" > /etc/zunoos/install-source.pin
modprobe -a loop dm_crypt xts vfat nls_cp437 nls_ascii nls_utf8
if [ "$mode" = failure ];then
 mkdir /space
 l=$(losetup --find --show "$d/capped.img")
 mount "$l" /space
 # Occupy this new controlled test filesystem before invoking either installer.
 avail=$(/usr/lib/zunoos/space-real-df -B1 --output=avail /space|tail -n1|tr -d ' ')
 fallocate -l "$((avail-32*1024*1024))" /space/lowspace-filler
 terminal=$(stty -g)
 echo SPACE_LOWSPACE_FRONTEND
 set +e
 zuno-provision "$source" /space/low.img "$a" "$hash" --create-new-image
 r=$?
 set -e
 test "$r" = 2;test ! -e /space/low.img.partial;test "$terminal" = "$(stty -g)"
 echo SPACE_LOWSPACE_BACKEND
 if zuno-install install "$source" /space/backend-low.img "$a" "$hash" --erase-new-virtual-disk;then exit 1;fi
 test ! -e /space/backend-low.img.partial
 echo SPACE_LOWSPACE_PASS
 rm /space/lowspace-filler
 touch /run/space-race-armed
 echo SPACE_RACE_FRONTEND
 set +e
 LD_PRELOAD=/usr/lib/zunoos/space-write-observer.so zuno-provision "$source" /space/failed.img "$a" "$hash" --create-new-image
 r=$?
 set -e
 test "$r" = 1;test -s /space/failed.img.partial;test "$terminal" = "$(stty -g)"
 test ! -e /space/failed.img;test ! -e /space/failed.luks-header
 before=$(stat -c '%d:%i:%s:%Y:%Z:%a' /space/failed.img.partial)
 set +e
 zuno-provision "$source" /space/failed.img "$a" "$hash" --create-new-image
 r=$?
 set -e
 test "$r" = 2
 if zuno-install install "$source" /space/failed.img "$a" "$hash" --erase-new-virtual-disk;then exit 1;fi
 test "$before" = "$(stat -c '%d:%i:%s:%Y:%Z:%a' /space/failed.img.partial)"
 test -z "$(find /run -maxdepth 1 -name 'zuno-install-*' -print)"
 # This filler is our own new test allocation; retain the failed partial.
 rm /space/race-filler
 sync -f /space
 umount /space
 losetup -d "$l"
 test -z "$(losetup -a)"
 echo SPACE_FAILURE_PASS
else
 echo SPACE_FRESH_RETRY
 zuno-provision "$source" "$d/installed.img" "$a" "$hash" --create-new-image
 test -s "$d/installed.img";test ! -e "$d/installed.img.partial";test -s "$d/installed.luks-header"
 echo SPACE_RETRY_PASS
fi
