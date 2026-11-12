#!/bin/sh
set -eu
export LC_ALL=C
grep -qw zuno.m6=verify /proc/cmdline || { printf 'M6_COLLECTOR_DISABLED\n'; exit 0; }
fail(){ printf 'M6_ERROR %s\n' "$1"; exit 1; }
seen(){ journalctl -b --no-pager -o cat -u zuno-session.service -u zuno-app.service -u zuno-picker.service -u zuno-portal.service | grep -q "$1"; }
wait_seen(){ n=0; until seen "$1"; do n=$((n+1)); [ "$n" -lt 400 ] || fail "wait-$1"; sleep .1; done; }
app_pid(){ systemctl show zuno-app.service -p MainPID --value; }
sample(){ phase=$1;i=1;while [ "$i" -le 3 ];do printf '%s_SAMPLE_BEGIN=%s uptime=%s\n' "$phase" "$i" "$(cut -d ' ' -f 1 /proc/uptime)";cat /proc/meminfo /proc/stat;printf '%s_SAMPLE_END=%s\n' "$phase" "$i";i=$((i+1));[ "$i" -gt 3 ] || sleep 5;done; }
pss(){
 phase=$1
 for role in zuno-shell weston zuno-platform zuno-app-runtime;do
  pids=$(pidof "$role" || true);set -- $pids;[ "$#" = 1 ] || fail "process-count-$role";pid=$1
  printf 'M6_PROCESS phase=%s role=%s pid=%s\n' "$phase" "$role" "$pid";grep -E '^(Uid|Threads):' "/proc/$pid/status";grep '^Pss:' "/proc/$pid/smaps_rollup";printf 'M6_PROCESS_END\n'
 done
 if [ "$phase" != idle ];then
  pid=$(app_pid);[ "$pid" -gt 1 ] || fail app-missing
  printf 'M6_PROCESS phase=%s role=zuno-settings pid=%s\n' "$phase" "$pid";grep -E '^(Uid|Threads):' "/proc/$pid/status";grep '^Pss:' "/proc/$pid/smaps_rollup";printf 'M6_PROCESS_END\n'
  if ls -l "/proc/$pid/fd" | grep -q /var/lib/zuno-documents;then fail document-fd-retained;fi
  printf 'M6_DOCUMENT_FDS_CLOSED phase=%s\n' "$phase"
 fi
}
printf 'M6_GUEST arch=%s\n' "$(uname -m)"
wait_seen 'ZUNO_M6 FRAME .* width=720 height=480'
printf 'M6_READY uptime=%s\n' "$(cut -d ' ' -f 1 /proc/uptime)"
/usr/bin/zuno-app-runtime verify
[ "$(app_pid)" = 0 ] || fail app-autolaunched
for who in zuno-app zuno-denied;do
 for req in 'LAUNCH 1' 'STOP 1';do runuser -u "$who" -- /usr/bin/zuno-app-runtime probe "$req" || fail lifecycle-denial;done
done
for req in 'LAUNCH 2' 'STOP 2';do runuser -u zuno -- /usr/bin/zuno-app-runtime probe "$req" || fail version-denial;done
for who in zuno-app zuno;do runuser -u "$who" -- env XDG_RUNTIME_DIR=/run/zuno WAYLAND_DISPLAY=wayland-0 /usr/lib/zunoos/shell-probe || fail shell-role-denial;done
runuser -u zuno-app -- /usr/lib/zunoos/ipc-check basic || fail platform-regression
runuser -u zuno-denied -- /usr/lib/zunoos/ipc-check denied || fail platform-policy-regression
sleep 60
sample M6
pss idle
printf 'M6_INPUT_BEGIN\n'
wait_seen 'ZUNO_M6 IPC_APPLIED .* reduced_motion=1 commits=1'
first=$(app_pid);[ "$first" -gt 1 ] || fail first-app
wait_seen 'ZUNO_M5 FILE_READ opened=1 '
printf 'M6_WARM_READY uptime=%s\n' "$(cut -d ' ' -f 1 /proc/uptime)"
sleep 10
sample M6_WARM
pss warm
[ "$(app_pid)" = "$first" ] || fail minimize-restarted-app
printf 'M6_WARM_END\n'
n=0;while systemctl is-active --quiet zuno-app.service;do n=$((n+1));[ "$n" -lt 400 ] || fail first-close;sleep .1;done
[ ! -e "/proc/$first" ] || fail first-pid-alive
[ "$(cat /var/lib/zuno-app/state)" = 1 ] || fail state-counter
printf 'M6_FIRST_CLOSED pid=%s state=1\nM6_RELAUNCH_BEGIN\n' "$first"
wait_seen 'ZUNO_M6 IPC_APPLIED .* reduced_motion=0 commits=1'
second=$(app_pid);[ "$second" -gt 1 ] && [ "$second" != "$first" ] || fail second-pid
journalctl -b _PID="$second" --no-pager -o cat | grep -q 'ZUNO_M5 RESTORE opened=1 grant=none' || fail restored-state
printf 'M6_SECOND_APP old=%s new=%s state=1\nM6_RECOVERY_READY uptime=%s\n' "$first" "$second" "$(cut -d ' ' -f 1 /proc/uptime)"
sleep 10
sample M6_RECOVERY
pss recovery
runuser -u zuno-app -- /usr/lib/zunoos/ipc-check get || fail final-setting-read
printf 'M6_RECOVERY_END\n'
wait_seen 'M6_SHELL_ACTION action=stop ok=true'
[ "$(app_pid)" = 0 ] && [ ! -e "/proc/$second" ] || fail final-cleanup
systemctl is-active --quiet zuno-session.service || fail compositor-exit
systemctl is-active --quiet zuno-portal.service || fail broker-exit
systemctl is-active --quiet zuno-platform.service || fail platform-exit
systemctl show zuno-app.service -p ActiveState -p Result -p ExecMainStatus
printf 'M6_FAILED_UNITS_BEGIN\n';systemctl --failed --no-legend --no-pager;printf 'M6_FAILED_UNITS_END\nM6_WORKFLOW_END\n'
