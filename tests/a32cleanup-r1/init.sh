#!/bin/sh
set -eu
trap 'r=$?;echo CLEANUP_EXIT=$r;sync;mount -o remount,ro /||:;poweroff -f' EXIT
mount -t proc proc /proc
mount -t sysfs sysfs /sys
mount -t devtmpfs devtmpfs /dev
mount -t tmpfs -o size=96M,mode=755 tmpfs /run
mkdir -p '/Volumes/Macintosh HD2/ZunoOS'
mount -t 9p -o trans=virtio,version=9p2000.L m12storage '/Volumes/Macintosh HD2/ZunoOS'
a=$(cat /etc/cleanup-arch);mode=$(cat /etc/cleanup-mode);d="/Volumes/Macintosh HD2/ZunoOS/build/a32cleanup-r1-$a";source=$d/install-template.img
hash=$(cut -d' ' -f1 "$d/base-image.sha256")
printf '%s %s\n' "$a" "$hash" > /etc/zunoos/install-source.pin
modprobe -a loop dm_crypt xts vfat nls_cp437 nls_ascii nls_utf8
echo CLEANUP_MODE=$mode
if [ "$mode" != retry ];then
 terminal=$(stty -g)
 set +e
 LD_PRELOAD=/usr/lib/zunoos/cleanup-fsync-fault.so zuno-provision "$source" "$d/$mode.img" "$a" "$hash" --create-new-image
 r=$?
 set -e
 test "$r" = 1;test "$terminal" = "$(stty -g)"
 test -s "$d/$mode.img";test -s "$d/$mode.luks-header"
 if [ "$mode" = unlinkfail ];then
  test "$(stat -c '%d:%i:%h' "$d/$mode.img")" = "$(stat -c '%d:%i:%h' "$d/$mode.img.partial")"
  test "$(stat -c '%h' "$d/$mode.img")" = 2
 else
  test ! -e "$d/$mode.img.partial";test "$(stat -c '%h' "$d/$mode.img")" = 1
 fi
 test -z "$(find /run -maxdepth 1 -name 'zuno-install-*' -print)";test -z "$(losetup -a)"
 echo CLEANUP_AMBIGUOUS_PRESERVED
else
 for c in unlinkfail syncfail;do
  before=$(stat -c '%d:%i:%s:%Y:%Z:%a:%h' "$d/$c.img")
  set +e
  zuno-provision "$source" "$d/$c.img" "$a" "$hash" --create-new-image
  r=$?
  set -e
  test "$r" = 2
  if zuno-install install "$source" "$d/$c.img" "$a" "$hash" --erase-new-virtual-disk;then exit 1;fi
  test "$before" = "$(stat -c '%d:%i:%s:%Y:%Z:%a:%h' "$d/$c.img")"
 done
 echo CLEANUP_REUSE_REFUSED
 zuno-provision "$source" "$d/installed.img" "$a" "$hash" --create-new-image
 test -s "$d/installed.img";test ! -e "$d/installed.img.partial";test -s "$d/installed.luks-header"
 echo CLEANUP_RETRY_PASS
fi
