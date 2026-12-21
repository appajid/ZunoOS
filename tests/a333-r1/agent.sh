#!/bin/sh
set -eu
trap 'r=$?;echo AB_AGENT_EXIT=$r' EXIT
port=/dev/virtio-ports/org.zunoos.abqa
exec 3<>"$port"
mount -t 9p -o trans=virtio,version=9p2000.L,ro abbundles /state/inbox
printf 'AB_AGENT_READY slot=%s version=%s\n' "$(sed -n 's/.*rauc.slot=\([^ ]*\).*/\1/p' /proc/cmdline)" "$(cat /usr/lib/zunoos/system-version)"
while IFS= read -r cmd <&3;do
 case "$cmd" in
 TRUST)
  /usr/lib/zunoos/a333-matrix.sh
  echo A333_TRUST_END;;
 BASELINE)
  set +e;/usr/lib/zunoos/zuno-trust-qa index old;r=$?;set -e;test "$r" = 2
  /usr/lib/zunoos/zuno-trust-qa index new
  set +e;/usr/lib/zunoos/zuno-trust-qa bootstrap compromised-root;r=$?;set -e;test "$r" = 2
  /usr/lib/zunoos/zuno-trust-qa bootstrap approved
  echo A333_BASELINE_OK;;
 CHECK)
  test "$(findmnt -n -o SOURCE /state)" = /dev/mapper/zuno-state
  test "$(cat /etc/machine-id)" = "$(cat /state/identity/machine-id)"
  test "$(findmnt -n -o FSTYPE /)" = squashfs
  test -f /state/installation-complete
  test "$(runuser -u zuno -- cat /var/lib/zuno-user/a32-persistence.txt)" = 'A32 saved safely'
  test "$(stat -c '%a:%u:%g' /var/lib/zuno-user/a32-persistence.txt)" = '600:996:988'
  grep '^root:[!*]' /etc/shadow >/dev/null
  if runuser -u zuno -- test -r /state/identity/shadow;then echo AB_PRIVACY_FAILED;exit 1;fi
  echo AB_IDENTITY_SHA=$(sha256sum /state/identity/machine-id|cut -d' ' -f1)
  echo AB_SHADOW_SHA=$(sha256sum /state/identity/shadow|cut -d' ' -f1)
  echo AB_KERNEL=$(uname -r)
  echo AB_UPDATER_SHA=$(sha256sum /usr/lib/zunoos/zuno-update|cut -d' ' -f1)
  /usr/lib/zunoos/zuno-update status
  for u in rauc.service zuno-update-install.service;do systemctl show "$u" -p ActiveState -p MainPID;done
  echo AB_CHECK_END;;
 SNAP)
  find /var/lib/zuno-user -mindepth 1 -exec sh -c '
   for p do
    type=other;hash=-
    if [ ! -L "$p" ];then
     if [ -f "$p" ];then type=file;hash=$(sha256sum < "$p"|cut -d" " -f1)
     elif [ -d "$p" ];then type=directory;fi
    fi
    meta=$(stat -c "%a %u %g" -- "$p");name=$(printf "%s" "${p#/var/lib/zuno-user/}"|base64 -w0)
    printf "AB_TREE %s %s %s %s\n" "$type" "$meta" "$hash" "$name"
   done' sh {} +
  echo AB_SNAP_END;;
 UPDATE|BADHEALTH)
  name=v2.raucb;[ "$cmd" != BADHEALTH ]||name=badhealth.raucb
  set +e;/usr/lib/zunoos/zuno-update stage "$name";r=$?;set -e
  if [ "$r" = 75 ];then
   n=0
   while [ "$r" = 75 ] && [ "$n" -lt 2400 ];do
    sleep 1;n=$((n+1));set +e;/usr/lib/zunoos/zuno-update stage-status;r=$?;set -e
   done
  fi
  test "$r" = 0
  test "$(busctl get-property de.pengutronix.rauc / de.pengutronix.rauc.Installer Operation)" = 's "idle"'
  echo AB_UPDATE_READY
  sync;systemctl reboot;;
 ROLLBACK)
  test "$(sed -n 's/.*rauc.slot=\([^ ]*\).*/\1/p' /proc/cmdline)" = B
  rauc status mark-active other
  systemctl stop rauc.service
  echo AB_OPERATOR_ROLLBACK_REQUESTED
  sync;systemctl reboot;;
 REBOOT) sync;systemctl reboot;;
 POWEROFF) sync;systemctl poweroff;;
 *) echo AB_UNKNOWN_COMMAND;exit 64;;
 esac
done
