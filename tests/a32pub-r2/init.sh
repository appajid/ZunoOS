#!/bin/sh
set -eu
trap 'r=$?;echo PUB_EXIT=$r;sync;mount -o remount,ro /||:;poweroff -f' EXIT
mount -t proc proc /proc
mount -t sysfs sysfs /sys
mount -t devtmpfs devtmpfs /dev
mount -t tmpfs -o size=96M,mode=755 tmpfs /run
mkdir -p '/Volumes/Macintosh HD2/ZunoOS'
mount -t 9p -o trans=virtio,version=9p2000.L m12storage '/Volumes/Macintosh HD2/ZunoOS'
a=$(cat /etc/pub-arch);mode=$(cat /etc/pub-mode);d="/Volumes/Macintosh HD2/ZunoOS/build/a32pub-r2-$a";source=$d/install-template.img
hash=$(cut -d' ' -f1 "$d/base-image.sha256")
printf '%s %s\n' "$a" "$hash" > /etc/zunoos/install-source.pin
modprobe -a loop dm_crypt xts vfat nls_cp437 nls_ascii nls_utf8
echo PUB_MODE=$mode
if [ "$mode" = fault ];then
 terminal=$(stty -g)
 set +e
 LD_PRELOAD=/usr/lib/zunoos/pub-fsync-fault.so zuno-provision "$source" "$d/published.img" "$a" "$hash" --create-new-image
 r=$?
 set -e
 test "$r" = 1;test "$terminal" = "$(stty -g)"
 test -s "$d/published.img";test -s "$d/published.img.partial";test -s "$d/published.luks-header"
 test "$(stat -c '%d:%i:%h' "$d/published.img")" = "$(stat -c '%d:%i:%h' "$d/published.img.partial")"
 test "$(stat -c '%h' "$d/published.img")" = 2
 test -z "$(find /run -maxdepth 1 -name 'zuno-install-*' -print)";test -z "$(losetup -a)"
 echo PUB_AMBIGUOUS_PRESERVED
else
 before=$(stat -c '%d:%i:%s:%Y:%Z:%a:%h' "$d/published.img")
 set +e
 zuno-provision "$source" "$d/published.img" "$a" "$hash" --create-new-image
 r=$?
 set -e
 test "$r" = 2
 if zuno-install install "$source" "$d/published.img" "$a" "$hash" --erase-new-virtual-disk;then exit 1;fi
 test "$before" = "$(stat -c '%d:%i:%s:%Y:%Z:%a:%h' "$d/published.img")"
 echo PUB_REUSE_REFUSED
 zuno-provision "$source" "$d/installed.img" "$a" "$hash" --create-new-image
 test -s "$d/installed.img";test ! -e "$d/installed.img.partial";test -s "$d/installed.luks-header"
 echo PUB_RETRY_PASS
fi
