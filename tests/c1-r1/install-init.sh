#!/bin/sh
set -eu
trap 'r=$?;echo C1_INSTALL_EXIT=$r;sync;mount -o remount,ro /||:;poweroff -f' EXIT
mount -t proc proc /proc;mount -t sysfs sysfs /sys;mount -t devtmpfs devtmpfs /dev
mkdir -p /run;mount -t tmpfs -o mode=0755,size=96M tmpfs /run
mkdir -p /c1;mount -t 9p -o trans=virtio,version=9p2000.L c1install /c1
modprobe -a loop dm_crypt xts vfat nls_cp437 nls_ascii nls_utf8
hash=$(cut -d' ' -f2 /etc/zunoos/install-source.pin);a=$(cut -d' ' -f1 /etc/zunoos/install-source.pin)
echo C1_FRESH_PROVISION_BEGIN
/usr/bin/zuno-provision /c1/install-template.img /c1/normal.img "$a" "$hash" --create-new-image
test -s /c1/normal.luks-header
# Public QA note only. Credentials still come from a hidden terminal read, never argv/env.
stty -echo;printf 'QA recovery unlock: ';IFS= read -r recovery;stty echo;echo
loop=$(losetup --find --show --partscan /c1/normal.img)
printf '%s' "$recovery"|cryptsetup open --key-file - "${loop}p6" c1-seed
unset recovery
mkdir /run/c1-state;mount /dev/mapper/c1-seed /run/c1-state
printf 'A32 saved safely' > /run/c1-state/zuno-user/a32-persistence.txt
chown 996:988 /run/c1-state/zuno-user/a32-persistence.txt;chmod 600 /run/c1-state/zuno-user/a32-persistence.txt
sync;umount /run/c1-state;cryptsetup close c1-seed;losetup -d "$loop"
echo C1_FRESH_PROVISION_PASS
