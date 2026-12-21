#!/bin/sh
set -eu
port=/dev/virtio-ports/org.zunoos.test
for n in $(seq 1 200);do [ ! -e "$port" ] || break;sleep .1;done
exec 3<>"$port"
trap 'r=$?; if [ "$r" != 0 ];then echo A22_AGENT_FAILURE=$r; systemctl show zuno-app.service zuno-picker.service zuno-portal.service zuno-platform.service zuno-controls.service --property=Id --property=MainPID --property=ActiveState; for p in ${old_owner:-0} ${old_app:-0} ${old_portal:-0} ${old_bus:-0} ${old_child:-0};do [ ! -r /proc/$p/status ] || cat /proc/$p/status;done; fi' EXIT
echo A22_AGENT_READY
owner(){
 owners=$(systemctl list-units --state=running --plain --no-legend 'zuno-login@*.service' | awk '{print $1}')
 [ "$(printf '%s\n' "$owners" | wc -l)" = 1 ];[ -n "$owners" ]
 systemctl show --property=MainPID --value "$owners"
}
pid(){ systemctl show --property=MainPID --value "$1"; }
capture_reset(){
 reset_pids="$(owner)"
 for u in zuno-app.service zuno-picker.service zuno-portal.service zuno-platform.service zuno-controls.service zuno-session-bus.service;do reset_pids="$reset_pids $(pid "$u")";done
}

while IFS= read -r cmd <&3;do
 case "$cmd" in
 LOCK_ACCOUNT)
  shadow_before=$(sha256sum /etc/shadow)
  awk -F: 'BEGIN{OFS=FS}$1=="zuno"{$2="!"$2}{print}' /etc/shadow > /run/a22-shadow
  chmod 600 /run/a22-shadow;mount --bind /run/a22-shadow /etc/shadow
  echo A22_ACCOUNT_LOCKED
  ;;
 EXPIRE_ACCOUNT)
  shadow_before=$(sha256sum /etc/shadow)
  awk -F: 'BEGIN{OFS=FS}$1=="zuno"{$8=1}{print}' /etc/shadow > /run/a22-shadow
  chmod 600 /run/a22-shadow;mount --bind /run/a22-shadow /etc/shadow
  echo A22_ACCOUNT_EXPIRED
  ;;
 RESTORE_ACCOUNT)
  umount /etc/shadow;test "$(sha256sum /etc/shadow)" = "$shadow_before";rm /run/a22-shadow
  echo A22_ACCOUNT_ORIGINAL_RESTORED
  ;;
 DUMP)
  echo A22_DUMP_BEGIN
  systemctl cat zuno-session.service zuno-platform.service zuno-update-health.service
  systemctl show zuno-platform.service --property=RequiredBy --property=WantedBy --property=TriggeredBy
  journalctl -b -u zuno-platform.service --no-pager -o cat -n40
  systemctl show zuno-session.service zuno-session-bus.service --property=Id --property=ActiveState --property=MainPID --property=ExecMainCode --property=ExecMainStatus --property=KillMode --property=Requires --property=BindsTo --property=PartOf
  for u in $(systemctl list-units --all --plain --no-legend 'zuno-login@*.service' | awk '{print $1}');do systemctl show "$u" --property=Id --property=ActiveState --property=MainPID --property=ExecMainCode --property=ExecMainStatus;done
  journalctl -b -u zuno-session.service -u zuno-session-bus.service -u 'zuno-login@*.service' --no-pager -o cat -n150
  journalctl -b -t systemd-coredump --no-pager -o cat -n20
  echo A22_DUMP_END
  ;;
 PRELOGIN)
  test ! -e /run/zuno-login/active
  if /usr/lib/zunoos/zuno-session-resources admit;then exit 1;fi
  set +e;systemctl start zuno-first-app.service zuno-app.service;start_status=$?;set -e
  echo A22_PRELOGIN_START_EXIT=$start_status
  test "$(pid zuno-app.service)" = 0
  test "$(pid zuno-portal.service)" = 0
  printf '00000000-0000-0000-0000-000000000000\n' > /run/zuno-login/active
  printf 'test-only stale marker\n' > /run/zuno-login/dirty
  if /usr/lib/zunoos/zuno-session-resources admit;then exit 1;fi
  /state/qa-tools/probe prelogin
  rm /run/zuno-login/active /run/zuno-login/dirty
  test "$(systemctl show --property=ActiveState --value zuno-first-app.service)" != active
  echo A22_PRELOGIN_DENIED
  ;;
 BASELINE)
  /usr/lib/zunoos/zuno-session-resources admit
  /state/qa-tools/probe snapshot-platform > /run/a22-platform-snapshot
  generation=$(cat /run/zuno-login/active);printf '%s\n' "$generation" > /run/a22-old-generation;old_owner=$(owner);old_app=$(pid zuno-app.service);old_portal=$(pid zuno-portal.service);old_bus=$(pid zuno-session-bus.service);old_platform=$(pid zuno-platform.service);old_controls=$(pid zuno-controls.service)
  echo "A22_BASELINE owner=$old_owner app=$old_app portal=$old_portal bus=$old_bus platform=$old_platform controls=$old_controls generation=$generation"
  ;;
 DUPLICATE)
  /state/qa-tools/probe duplicate
  test "$(cat /run/zuno-login/active)" = "$generation"
  ;;
 LOCK_IDENTITY)
  test "$(owner)" = "$old_owner";test "$(cat /run/zuno-login/active)" = "$generation"
  echo A22_LOCK_OWNER_UNCHANGED
  ;;
 ADD_CHILD) pid zuno-app.service > /run/a22-app-pid;/state/qa-tools/probe app-child;old_child=$(cat /run/a22-child-pid) ;;
 HOLD_BUS) /state/qa-tools/probe hold-bus & bus_probe=$! ;;
 HOLD_PORTAL) /state/qa-tools/probe hold-portal & portal_probe=$! ;;
 HIDE_PICKER) systemctl stop zuno-picker.service;echo A22_PICKER_HIDDEN ;;
 LOGGED_OUT)
  set -x
  sleep 1
  test ! -e /run/zuno-login/active;test ! -e /run/zuno-login/dirty
  for u in zuno-app.service zuno-picker.service zuno-portal.service;do test "$(pid "$u")" = 0;done
  for old in "$old_owner" "$old_app" "$old_portal" "$old_bus" "$old_child" "$old_platform" "$old_controls";do test "$old" = 0 || test ! -e "/proc/$old";done
  wait "$bus_probe";wait "$portal_probe"
  test "$(systemctl show --property=ActiveState --value zuno-first-app.service)" != active
  set +x
  /state/qa-tools/probe stale-platform
  current_platform=$(pid zuno-platform.service)
  echo "A22_MACHINE_PLATFORM_CURRENT_PID=$current_platform"
  if [ -d /sys/fs/cgroup/system.slice/zuno-app.service ];then test -z "$(cat /sys/fs/cgroup/system.slice/zuno-app.service/cgroup.procs)";fi
  echo A22_OLD_PROCESSES_AND_CONNECTIONS_CLEARED
  ;;
 RELOGIN)
  /usr/lib/zunoos/zuno-session-resources admit
  test "$(cat /run/zuno-login/active)" != "$generation"
  /state/qa-tools/probe stale-controls
  /state/qa-tools/probe stale-portal
  echo A22_FRESH_GENERATION
  ;;
 RESOURCE)
  p=$(owner)
  for n in 1 2 3;do awk '/^Pss:/{print "A22_OWNER_PSS_KIB "$2}' "/proc/$p/smaps_rollup";done
  for n in 1 2;do awk '{print "A22_OWNER_CPU_TICKS "$14+$15}' "/proc/$p/stat";sleep 1;done
  for n in 1 2 3;do awk '/^MemTotal:/{t=$2}/^MemAvailable:/{a=$2}END{print "A22_SYSTEM_USED_KIB "t-a}' /proc/meminfo;sleep 1;done
  awk '/^cpu /{t=0;for(i=2;i<=9;i++)t+=$i;print t,$5+$6}' /proc/stat > /run/a22-cpu-before
  sleep 3
  awk '/^cpu /{t=0;for(i=2;i<=9;i++)t+=$i;print t,$5+$6}' /proc/stat > /run/a22-cpu-after
  awk 'NR==1{t=$1;i=$2;next}END{if($1<=t)exit 1;print "A22_SYSTEM_QUIET_CPU_PERCENT "100*(($1-t)-($2-i))/($1-t)}' /run/a22-cpu-before /run/a22-cpu-after
  ;;
 KILL_LAUNCHER)
  capture_reset
  found=0
  for p in /proc/[0-9]*/comm;do
   IFS= read -r comm < "$p" 2>/dev/null || continue
   [ "$comm" = zuno-shell ] || continue
   target=${p#/proc/};target=${target%/comm};kill -KILL "$target";found=$((found+1))
  done
  test "$found" = 1;echo A22_LAUNCHER_KILLED
  ;;
 KILL_OWNER) capture_reset;kill -KILL "$(owner)";echo A22_OWNER_KILLED ;;
 KILL_APP) p=$(pid zuno-app.service);test "$p" -gt 0;kill -KILL "$p";echo A22_APP_KILLED ;;
 RESTART_COMPOSITOR) capture_reset;set +e;systemctl restart zuno-session.service;restart_status=$?;set -e;echo "A22_COMPOSITOR_RESTART_REQUESTED exit=$restart_status" ;;
 CHECK_RESET)
  sleep 1
  test ! -e /run/zuno-login/active;test ! -e /run/zuno-login/dirty
  for u in zuno-app.service zuno-picker.service zuno-portal.service;do test "$(pid "$u")" = 0;done
  for old in $reset_pids;do test "$old" = 0 || test ! -e "/proc/$old";done
  if /usr/lib/zunoos/zuno-session-resources admit;then exit 1;fi
  test "$(systemctl show --property=ActiveState --value zuno-first-app.service)" != active
  echo "A22_RESET_MACHINE_PLATFORM_PID=$(pid zuno-platform.service)"
  echo A22_RESET_IS_CLOSED
  ;;
 MASK_CLEANUP)
  mount --bind /dev/null /etc/systemd/system/zuno-session-bus.service
  systemctl daemon-reload
  test "$(systemctl show --property=LoadState --value zuno-session-bus.service)" = masked
  echo A22_CLEANUP_FAULT_ARMED
  ;;
 CHECK_FAILED)
  test ! -e /run/zuno-login/active;test -f /run/zuno-login/dirty
  if /usr/lib/zunoos/zuno-session-resources admit;then exit 1;fi
  echo A22_FAILED_CLEANUP_REFUSES_ADMISSION
  ;;
 RECOVER)
  umount /etc/systemd/system/zuno-session-bus.service
  systemctl daemon-reload
  test "$(systemctl show --property=LoadState --value zuno-session-bus.service)" = loaded
  for n in $(seq 1 50);do /usr/lib/zunoos/zuno-session-resources recover || true;[ -e /run/zuno-login/dirty ] || break;sleep .2;done
  test ! -e /run/zuno-login/dirty
  echo A22_RECOVERY_REQUESTED
  ;;
 SHUTDOWN) sync;systemctl poweroff;;
 *) echo A22_UNKNOWN_COMMAND;exit 1;;
 esac
done
