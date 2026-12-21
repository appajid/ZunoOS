#!/bin/sh
set -eu
probe=/usr/lib/zunoos/qa/runtime-probe
app_pid(){ systemctl show -p MainPID --value zuno-app.service; }
isolation(){
 pid=$(app_pid);test "$pid" -gt 1
 test "$(stat -c '%u %g %a' /run/zuno)" = '996 988 700'
 test "$(stat -c '%u %g %a' /run/zuno-lock)" = '996 988 700'
 test "$(stat -c '%u %g %a' /run/zuno-app-wayland)" = '993 988 700'
 test -S /run/zuno/wayland-0
 test "$(stat -c '%g %a' /run/zuno/wayland-0)" = '988 660'
 test "$(awk '/^Uid:/ {print $2}' /proc/$pid/status)" = 993
 tr '\0' '\n' < /proc/$pid/environ | grep '^XDG_RUNTIME_DIR=/run/zuno-app-wayland$'
 for uid in 993 65534;do
  setpriv --reuid="$uid" --regid=988 --clear-groups "$probe" deny-read /run/zuno
  setpriv --reuid="$uid" --regid=988 --clear-groups "$probe" deny-connect /run/zuno/wayland-0
 done
 setpriv --reuid=65534 --regid=988 --clear-groups "$probe" deny-read /run/zuno-app-wayland
 nsenter -t "$pid" -m -- setpriv --reuid=993 --regid=988 --clear-groups /usr/bin/stat -c %a /run/zuno-app-wayland
 nsenter -t "$pid" -m -- setpriv --reuid=993 --regid=988 --clear-groups "$probe" connect /run/zuno-app-wayland/wayland-0
 nsenter -t "$pid" -m -- setpriv --reuid=993 --regid=988 --clear-groups "$probe" deny-read /run/zuno
 nsenter -t "$pid" -m -- setpriv --reuid=65534 --regid=988 --clear-groups "$probe" deny-connect /run/zuno-app-wayland/wayland-0
 source=$(stat -c '%d:%i' /run/zuno/wayland-0)
 bound=$(nsenter -t "$pid" -m -- stat -c '%d:%i' /run/zuno-app-wayland/wayland-0)
 test "$source" = "$bound"
 nsenter -t "$pid" -m -- findmnt -n -o OPTIONS -T /run/zuno-app-wayland/wayland-0 | grep -E '(^|,)ro(,|$)'
 printf 'M143_SOCKET_INODE %s app_pid=%s\n' "$source" "$pid"
 echo M143_ISOLATION_VERIFIED
}
case "$1" in
 ISOLATION) isolation;;
 RESTART_SESSION)
 old=$(app_pid);test "$old" -gt 1
 session=$(systemctl show -p MainPID --value zuno-session.service)
 systemctl restart zuno-session.service
 echo M144_WAITING_FOR_AUTOMATIC_APP_RESTART
 for n in $(seq 1 900);do
  now=$(app_pid)
  if [ "$now" -gt 1 ] && [ "$now" != "$old" ] && systemctl is-active --quiet zuno-app.service;then break;fi
  sleep .1
 done
 test "$(systemctl show -p MainPID --value zuno-session.service)" != "$session"
 test "$(app_pid)" -gt 1;test "$(app_pid)" != "$old"
 test ! -d "/proc/$old"
 isolation
 echo M143_SESSION_RESTART_VERIFIED;;
 MISSING_ENDPOINT)
 systemctl stop zuno-app.service
 test -S /run/zuno/wayland-0;test ! -e /run/zuno/wayland-0.m143-held
 mv /run/zuno/wayland-0 /run/zuno/wayland-0.m143-held
 trap 'mv /run/zuno/wayland-0.m143-held /run/zuno/wayland-0' EXIT
 if systemctl start zuno-app.service;then echo M143_UNEXPECTED_START;exit 1;fi
 test "$(app_pid)" = 0
 test "$(systemctl show -p Result --value zuno-app.service)" = exit-code
 journalctl -b -u zuno-app.service --no-pager -n15
 mv /run/zuno/wayland-0.m143-held /run/zuno/wayland-0
 trap - EXIT
 systemctl reset-failed zuno-app.service
 systemctl start zuno-app.service
 isolation
 echo M143_MISSING_ENDPOINT_RECOVERED;;
 *)exit 64;;
esac
