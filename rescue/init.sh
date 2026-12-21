#!/bin/sh
# Ordinary offline operator console. No host shares or fixed QA command agent.
export PATH=/usr/sbin:/usr/bin:/sbin:/bin LC_ALL=C
umask 077
mount -t proc proc /proc
mount -t sysfs sysfs /sys
mount -t devtmpfs devtmpfs /dev
mount -t tmpfs -o mode=0755,size=128M tmpfs /run
mount -t tmpfs -o mode=1777,size=64M tmpfs /tmp
mkdir -p /dev/pts;mount -t devpts devpts /dev/pts
modprobe -a loop dm_crypt xts vfat nls_cp437 nls_ascii nls_utf8
/usr/lib/systemd/systemd-udevd --daemon
udevadm trigger;udevadm settle
# Bind the payload to the disk that actually supplied our rescue root.
root_path=$(readlink -f "/sys/dev/block/$(findmnt -rn -o MAJ:MIN / | awk '{print $1}')")
parent=${root_path%/*}
payload=
if [ "$(cat "$root_path/partition" 2>/dev/null)" = 3 ]; then
 for sibling in "$parent"/*; do
  [ -f "$sibling/partition" ] || continue
  [ "$(cat "$sibling/partition")" = 4 ] || continue
  device=/dev/${sibling##*/}
  [ "$(blkid -s LABEL -o value "$device")" = C2PAYLOAD ] && payload=$device
 done
fi
[ -n "$payload" ] && mount -t ext4 -o ro,noload "$payload" /payload || { echo 'C2 media payload unavailable';exec sh; }
if [ "${parent##*/}" = vda ] && [ "$(blkid -s TYPE -o value /dev/vdb)" = ext4 ] && [ "$(blkid -s LABEL -o value /dev/vdb)" = ZUNOWORK ];then
 mount /dev/vdb /work || echo 'Workspace mount failed'
else echo 'No supported ext4 ZUNOWORK workspace; no disk formatted.';fi
printf '\nZunoOS independent offline installation / rescue console\n'
echo 'Only new regular image files on ext4 are supported. Physical installation is unsupported.'
echo 'Read /usr/share/zunoos/rescue-operator.txt. Keep private headers and credentials safe.'
echo "ZUNO_RESCUE_READY arch=$(cat /etc/zunoos/rescue-arch) kernel=$(uname -r)"
export PS1='ZUNO_RESCUE# '
while :;do /bin/sh -i;echo 'Console exited. Reopening; use sync and poweroff -f to stop.';done
