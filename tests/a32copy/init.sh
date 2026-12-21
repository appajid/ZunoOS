#!/bin/sh
set -eu
trap 'r=$?;echo COPY_EXIT=$r;sync;mount -o remount,ro /||:;poweroff -f' EXIT
mount -t proc proc /proc
mount -t sysfs sysfs /sys
mount -t devtmpfs devtmpfs /dev
mount -t tmpfs -o size=96M,mode=755 tmpfs /run
mkdir -p '/Volumes/Macintosh HD2/ZunoOS'
mount -t 9p -o trans=virtio,version=9p2000.L m12storage '/Volumes/Macintosh HD2/ZunoOS'
a=$(cat /etc/copy-arch);mode=$(cat /etc/copy-mode);d="/Volumes/Macintosh HD2/ZunoOS/build/a32copy-r1-$a";source=$d/install-template.img
hash=$(cut -d' ' -f1 "$d/base-image.sha256")
printf '%s %s\n' "$a" "$hash" > /etc/zunoos/install-source.pin
modprobe -a loop dm_crypt xts vfat nls_cp437 nls_ascii nls_utf8
echo COPY_MODE=$mode
if [ "$mode" = cut ];then
 LD_PRELOAD=/usr/lib/zunoos/copy-write-gate.so zuno-provision "$source" "$d/interrupted.img" "$a" "$hash" --create-new-image
 echo COPY_UNEXPECTED_COMPLETION;exit 1
fi
before=$(stat -c '%d:%i:%s:%Y:%Z:%a' "$d/interrupted.img.partial")
set +e
zuno-provision "$source" "$d/interrupted.img" "$a" "$hash" --create-new-image
r=$?
set -e
test "$r" = 2
if zuno-install install "$source" "$d/interrupted.img" "$a" "$hash" --erase-new-virtual-disk;then exit 1;fi
test "$before" = "$(stat -c '%d:%i:%s:%Y:%Z:%a' "$d/interrupted.img.partial")"
test ! -e "$d/interrupted.img";test ! -e "$d/interrupted.luks-header"
echo COPY_REUSE_REFUSED
zuno-provision "$source" "$d/installed.img" "$a" "$hash" --create-new-image
test -s "$d/installed.img";test ! -e "$d/installed.img.partial";test -s "$d/installed.luks-header"
echo COPY_RETRY_PASS
