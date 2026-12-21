#!/bin/sh
set -eu
trap 'r=$?;echo CRYPT_EXIT=$r;sync;mount -o remount,ro /||:;poweroff -f' EXIT
mount -t proc proc /proc
mount -t sysfs sysfs /sys
mount -t devtmpfs devtmpfs /dev
mount -t tmpfs -o size=96M,mode=755 tmpfs /run
mkdir -p '/Volumes/Macintosh HD2/ZunoOS'
mount -t 9p -o trans=virtio,version=9p2000.L m12storage '/Volumes/Macintosh HD2/ZunoOS'
a=$(cat /etc/cryptfault-arch);mode=$(cat /etc/cryptfault-mode);d="/Volumes/Macintosh HD2/ZunoOS/build/a32crypt-r1-$a";source=$d/install-template.img
hash=$(cut -d' ' -f1 "$d/base-image.sha256")
printf '%s %s\n' "$a" "$hash" > /etc/zunoos/install-source.pin
modprobe -a loop dm_crypt xts vfat nls_cp437 nls_ascii nls_utf8
echo CRYPT_MODE=$mode
if [ "$mode" != retry ];then
 terminal=$(stty -g)
 set +e
 zuno-provision "$source" "$d/$mode.img" "$a" "$hash" --create-new-image
 r=$?
 set -e
 test "$r" = 1;test "$terminal" = "$(stty -g)"
 test -s "$d/$mode.img.partial";test ! -e "$d/$mode.img";test ! -e "$d/$mode.luks-header"
 test -z "$(find /run -maxdepth 1 -name 'zuno-install-*' -print)"
 test -z "$(losetup -a)"
 if dmsetup ls --noheadings 2>/dev/null | grep -q zuno-install;then exit 1;fi
 echo CRYPT_CLEANUP_PASS
else
 for failed in keyfail headerfail;do
  before=$(stat -c '%d:%i:%s:%Y:%Z:%a' "$d/$failed.img.partial")
  set +e
  zuno-provision "$source" "$d/$failed.img" "$a" "$hash" --create-new-image
  r=$?
  set -e
  test "$r" = 2
  if zuno-install install "$source" "$d/$failed.img" "$a" "$hash" --erase-new-virtual-disk;then exit 1;fi
  test "$before" = "$(stat -c '%d:%i:%s:%Y:%Z:%a' "$d/$failed.img.partial")"
  test ! -e "$d/$failed.img";test ! -e "$d/$failed.luks-header"
 done
 echo CRYPT_REUSE_REFUSED
 zuno-provision "$source" "$d/installed.img" "$a" "$hash" --create-new-image
 test -s "$d/installed.img";test ! -e "$d/installed.img.partial";test -s "$d/installed.luks-header"
 echo CRYPT_RETRY_PASS
fi
