#!/bin/sh
set -eu
guard(){
 test "$(systemctl show -p ActiveState --value zuno-session-guard.service)" = active
 test "$(systemctl show -p SubState --value zuno-session-guard.service)" = exited
 test "$(systemctl show -p MainPID --value zuno-session-guard.service)" = 0
 cg=$(systemctl show -p ControlGroup --value zuno-session-guard.service)
 if [ -n "$cg" ] && [ -f "/sys/fs/cgroup$cg/cgroup.procs" ];then test -z "$(cat "/sys/fs/cgroup$cg/cgroup.procs")";fi
 test "$(stat -c '%u %g %a' /run/zuno-lock)" = '996 988 700'
 test "$(systemctl show -p RuntimeDirectory --value zuno-session.service)" = zuno
 test "$(systemctl show -p RuntimeDirectoryPreserve --value zuno-session.service)" = restart
 echo M145_GUARD_NO_RESIDENT_PID
}
marker(){
 test -f /run/zuno-lock/locked;test ! -L /run/zuno-lock/locked
 test "$(stat -c '%u %a %s' /run/zuno-lock/locked)" = '996 600 0'
}
removed(){
 test "$(systemctl show -p MainPID --value zuno-session.service)" = 0
 test "$(systemctl show -p MainPID --value zuno-app.service)" = 0
 test ! -e /run/zuno;test ! -e /run/zuno-app-wayland
 guard
 echo M145_DISPOSABLE_RUNTIME_REMOVED
}
sentinel(){
 runuser -u zuno -- sh -c 'umask 077;printf runtime-generation > /run/zuno/m145-session-sentinel'
}
case "$1" in
 CHECK) guard;;
 UNLOCKED_STOP_START)
 guard;test ! -e /run/zuno-lock/locked
 gid=$(stat -c '%d:%i' /run/zuno-lock);sentinel
 test "$(systemctl show -p MainPID --value zuno-app.service)" -gt 1
 runuser -u zuno-app -- sh -c 'umask 077;printf app-generation > /run/zuno-app-wayland/m145-app-sentinel'
 systemctl stop zuno-session.service;removed
 test ! -e /run/zuno-lock/locked;test "$(stat -c '%d:%i' /run/zuno-lock)" = "$gid"
 systemctl start zuno-session.service;guard
 test ! -e /run/zuno/m145-session-sentinel
 test ! -e /run/zuno-lock/locked
 echo M145_UNLOCKED_STOP_START_VERIFIED;;
 LOCKED_STOP_START)
 guard;marker;mid=$(stat -c '%d:%i' /run/zuno-lock/locked);sentinel
 systemctl stop zuno-session.service;removed;marker
 test "$(stat -c '%d:%i' /run/zuno-lock/locked)" = "$mid"
 systemctl start zuno-session.service;guard;marker
 test ! -e /run/zuno/m145-session-sentinel
 test "$(stat -c '%d:%i' /run/zuno-lock/locked)" = "$mid"
 echo M145_LOCKED_STOP_START_VERIFIED;;
 APP_GUARD_DENIAL)
 guard;marker;mid=$(stat -c '%d:%i' /run/zuno-lock/locked)
 set +e
 timeout 10 runuser -u zuno-app -- systemctl --no-ask-password stop zuno-session-guard.service
 rc=$?;set -e
 test "$rc" -ne 0;test "$rc" -ne 124
 guard;marker;test "$(stat -c '%d:%i' /run/zuno-lock/locked)" = "$mid"
 echo M145_UNPRIVILEGED_GUARD_STOP_DENIED;;
 LOCKED_CRASH_START)
 guard;marker;mid=$(stat -c '%d:%i' /run/zuno-lock/locked);sentinel
 systemctl kill --kill-whom=main --signal=KILL zuno-session.service
 for n in $(seq 1 300);do
  if [ "$(systemctl show -p MainPID --value zuno-session.service)" = 0 ] && [ "$(systemctl show -p MainPID --value zuno-app.service)" = 0 ] && [ ! -e /run/zuno ] && [ ! -e /run/zuno-app-wayland ];then break;fi
  sleep .1
 done
 removed;marker
 test "$(systemctl show -p Result --value zuno-session.service)" = signal
 test "$(systemctl show -p ExecMainStatus --value zuno-session.service)" = 9
 test "$(stat -c '%d:%i' /run/zuno-lock/locked)" = "$mid"
 echo M145_INTENTIONAL_SIGKILL_CLEANUP_VERIFIED
 systemctl reset-failed zuno-session.service
 systemctl start zuno-session.service;guard;marker
 test ! -e /run/zuno/m145-session-sentinel
 test "$(stat -c '%d:%i' /run/zuno-lock/locked)" = "$mid"
 echo M145_LOCKED_CRASH_START_VERIFIED;;
 *)exit 64;;
esac
