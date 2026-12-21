#!/bin/sh
set -eu
trap 'r=$?;echo A32_INSTALL_EXIT=$r;sync;mount -o remount,ro /||:;poweroff -f' EXIT
mount -t proc proc /proc
mount -t sysfs sysfs /sys
mount -t devtmpfs devtmpfs /dev
mkdir -p /run;mount -t tmpfs -o mode=0755,size=96M tmpfs /run
mkdir -p '/Volumes/Macintosh HD2/ZunoOS'
mount -t 9p -o trans=virtio,version=9p2000.L m12storage '/Volumes/Macintosh HD2/ZunoOS'
a=$(cat /etc/a32-arch);mode=$(cat /etc/a32-mode);d="/Volumes/Macintosh HD2/ZunoOS/build/a32-r2-$a";source=$d/install-template.img
hash=$(cut -d' ' -f1 "$d/base-image.sha256")
modprobe -a loop dm_crypt xts vfat nls_cp437 nls_ascii nls_utf8
printf '%s %s\n' "$a" "$hash" > /etc/zunoos/install-source.pin;chmod 644 /etc/zunoos/install-source.pin
if [ "$mode" = cut ];then
 touch /run/a32-cut-armed
 echo A32_MODE=cut
 /usr/bin/zuno-provision "$source" "$d/interrupted.img" "$a" "$hash" --create-new-image
 echo A32_UNEXPECTED_CUT_COMPLETED
 exit 1
fi
# Same destination must refuse retained artifacts without consuming credentials.
echo A32_MODE=retry
before=$(stat -c "%d:%i:%s:%Y:%Z:%a" "$d/interrupted.img.partial")
set +e
/usr/bin/zuno-provision "$source" "$d/interrupted.img" "$a" "$hash" --create-new-image
r=$?
set -e
test "$r" = 2;test ! -e "$d/interrupted.img";test "$(stat -c "%d:%i:%s:%Y:%Z:%a" "$d/interrupted.img.partial")" = "$before"
if /usr/bin/zuno-install install "$source" "$d/interrupted.img" "$a" "$hash" --erase-new-virtual-disk;then exit 1;fi
test "$(stat -c "%d:%i:%s:%Y:%Z:%a" "$d/interrupted.img.partial")" = "$before";echo A32_REUSE_REFUSED_STAT_UNCHANGED
# Ordinary retry uses the packaged tools and no checkpoint wrappers/QA flags.
echo A32_FRESH_RETRY
/usr/bin/zuno-provision "$source" "$d/installed.img" "$a" "$hash" --create-new-image
test -s "$d/installed.img";test ! -e "$d/installed.img.partial";test -s "$d/installed.luks-header"
echo A32_PUBLISHED_INSTALL_PASS
