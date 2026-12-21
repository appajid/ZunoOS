#!/bin/sh
set -eu
trap 'r=$?;echo C1_AGENT_EXIT=$r' EXIT
exec 3<>/dev/virtio-ports/org.zunoos.abqa
mount -t 9p -o trans=virtio,version=9p2000.L,ro abbundles /state/inbox
printf 'C1_AGENT_READY slot=%s version=%s\n' "$(sed -n 's/.*rauc.slot=\([^ ]*\).*/\1/p' /proc/cmdline)" "$(cat /usr/lib/zunoos/system-version)"
while IFS= read -r cmd <&3;do
 case "$cmd" in
 CHECK)
 test "$(findmnt -n -o SOURCE /state)" = /dev/mapper/zuno-state
 test "$(cat /etc/machine-id)" = "$(cat /state/identity/machine-id)"
 test "$(cat /var/lib/zuno-user/a32-persistence.txt)" = 'A32 saved safely'
 test "$(stat -c '%a:%u:%g' /var/lib/zuno-user/a32-persistence.txt)" = '600:996:988'
 /usr/lib/zunoos/zuno-update status
 echo C1_CHECK_END;;
 SNAP)
 find /var/lib/zuno-user -mindepth 1 -exec sh -c 'for p do type=other;hash=-;if [ ! -L "$p" ];then if [ -f "$p" ];then type=file;hash=$(sha256sum < "$p"|cut -d" " -f1);elif [ -d "$p" ];then type=directory;fi;fi;meta=$(stat -c "%a %u %g" -- "$p");name=$(printf "%s" "${p#/var/lib/zuno-user/}"|base64 -w0);printf "AB_TREE %s %s %s %s\n" "$type" "$meta" "$hash" "$name";done' sh {} +
 echo C1_SNAP_END;;
 ADMISSION) /usr/lib/zunoos/c1-admission-tests;echo C1_ADMISSION_END;;
 UPDATE|BADHEALTH)
 name=good.raucb;[ "$cmd" != BADHEALTH ]||name=badhealth.raucb
 set +e;/usr/lib/zunoos/zuno-update stage "$name";r=$?;set -e
 if [ "$r" = 75 ];then while [ "$r" = 75 ];do sleep 1;set +e;/usr/lib/zunoos/zuno-update stage-status;r=$?;set -e;done;fi
 test "$r" = 0
 echo C1_UPDATE_READY
 sync;systemctl reboot;;
 REBOOT) sync;systemctl reboot;;
 POWEROFF) sync;systemctl poweroff;;
 *) exit 64;;
 esac
done
