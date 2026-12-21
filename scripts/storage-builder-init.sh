#!/bin/bash
# PID1 bootstrap for the retained, disposable compiler VM only.
set -eu
export PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin
mountpoint -q /proc || mount -t proc proc /proc
mountpoint -q /sys || mount -t sysfs sysfs /sys
mountpoint -q /dev || mount -t devtmpfs devtmpfs /dev
mkdir -p /dev/pts /mnt/zuno
mountpoint -q /dev/pts || mount -t devpts devpts /dev/pts
mountpoint -q /mnt/zuno || mount -t 9p -o trans=virtio,version=9p2000.L zuno /mnt/zuno
storage=$(python3 -c 'import json;print(json.load(open("/mnt/zuno/config/storage.local.json"))["storage_root"])')
hostrepo=$(python3 -c 'import json;print(json.load(open("/mnt/zuno/config/storage.local.json"))["source_repo"])')
private=$(python3 -c 'import json;print(json.load(open("/mnt/zuno/config/storage.local.json"))["private_root"])')
mkdir -p "$storage" "$hostrepo" "$private"
mountpoint -q "$storage" || mount -t 9p -o trans=virtio,version=9p2000.L zuno-storage "$storage"
mountpoint -q "$private" || mount -t 9p -o trans=virtio,version=9p2000.L zuno-private "$private"
# Host-absolute aliases, including the private signing-key link, resolve in Linux too.
mountpoint -q "$hostrepo" || mount --bind /mnt/zuno "$hostrepo"
modprobe loop
mountpoint -q /proc/sys/fs/binfmt_misc || mount -t binfmt_misc binfmt_misc /proc/sys/fs/binfmt_misc
if [ ! -e /proc/sys/fs/binfmt_misc/qemu-x86_64 ];then cat /usr/lib/binfmt.d/qemu-x86_64.conf > /proc/sys/fs/binfmt_misc/register;fi
cd /mnt/zuno
printf 'ZUNO_BUILDER_STORAGE_READY\n'
exec /bin/bash
