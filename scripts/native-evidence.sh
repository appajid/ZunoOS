#!/bin/sh
# Development-fixture collector. Fault injection never runs in a user session.
set -eu
export LC_ALL=C
grep -qw zuno.m4=verify /proc/cmdline || { printf 'M4_COLLECTOR_DISABLED no-verification-boot-flag\n'; exit 0; }
fail() { printf 'M4_ERROR %s\n' "$1"; exit 1; }
seen() { journalctl -b -u zuno-session.service --no-pager -o cat | grep -q "$1"; }
wait_seen() {
    n=0
    until seen "$1"; do
        n=$((n+1)); [ "$n" -lt 180 ] || fail "waiting-for-$1"
        sleep 0.1
    done
}
sample() {
    phase=$1
    i=1
    while [ "$i" -le 3 ]; do
        printf '%s_SAMPLE_BEGIN=%s uptime=%s\n' "$phase" "$i" "$(cut -d ' ' -f 1 /proc/uptime)"
        cat /proc/meminfo /proc/stat
        printf '%s_SAMPLE_END=%s\n' "$phase" "$i"
        i=$((i+1)); [ "$i" -gt 3 ] || sleep 5
    done
}
service_pss() {
    pid=$(systemctl show zuno-platform.service -p MainPID --value)
    [ "$pid" -gt 1 ] || fail missing-service
    awk '$1=="Pss:"{print $2}' "/proc/$pid/smaps_rollup"
}
pss() {
    phase=$1; total=0; mapped=0; skipped=0
    for f in /proc/[0-9]*/smaps_rollup; do
        v=$(awk '$1=="Pss:"{print $2}' "$f" 2>/dev/null) || { skipped=$((skipped+1)); continue; }
        total=$((total+${v:-0})); mapped=$((mapped+1))
    done
    printf 'M4_TOTAL_PSS phase=%s kib=%s mapped=%s skipped=%s\n' "$phase" "$total" "$mapped" "$skipped"
    for role in zuno-platform zuno-settings weston; do
        for pid in $(pidof "$role" || true); do
            printf 'M4_PROCESS phase=%s role=%s pid=%s\n' "$phase" "$role" "$pid"
            grep -E '^(Uid|Gid|VmRSS|Threads):' "/proc/$pid/status"
            grep -E '^(Pss|Private_Dirty):' "/proc/$pid/smaps_rollup"
            printf 'M4_PROCESS_END\n'
        done
    done
}
printf 'M4_GUEST arch=%s\n' "$(uname -m)"
wait_seen 'ZUNO_M4 FRAME '
wait_seen 'ZUNO_M4 IPC_READY .* revision=0 reduced_motion=0 commits=0'
printf 'M4_READY uptime=%s\n' "$(cut -d ' ' -f 1 /proc/uptime)"
systemctl show zuno-session.service -p User -p Group -p ActiveState -p MainPID
systemctl show zuno-platform.service -p User -p Group -p ActiveState -p MainPID -p NRestarts
sleep 60
sample M4
pss idle
printf 'M4_FAILED_UNITS_BEGIN\n'
systemctl --failed --no-legend --no-pager
printf 'M4_FAILED_UNITS_END\n'
printf 'M4_SERVICE_PRE_STRESS_PSS_KIB=%s\n' "$(service_pss)"
printf 'M4_STRESS_BEGIN\n'
runuser -u zuno -- /usr/lib/zunoos/ipc-check basic || fail protocol-checks
runuser -u zuno-denied -- /usr/lib/zunoos/ipc-check denied || fail authorization-checks
sleep 2
printf 'M4_SERVICE_POST_STRESS_PSS_KIB=%s\n' "$(service_pss)"
printf 'M4_STRESS_END\nM4_INPUT_BEGIN\n'
wait_seen 'ZUNO_M4 IPC_APPLIED .* revision=23 reduced_motion=1 commits=21'
printf 'M4_WARM_READY uptime=%s\n' "$(cut -d ' ' -f 1 /proc/uptime)"
sleep 10
sample M4_WARM
pss warm
printf 'M4_POST_INPUT_END\n'
pid=$(systemctl show zuno-platform.service -p MainPID --value)
[ "$pid" -gt 1 ] || fail missing-service
kill -STOP "$pid"
printf 'M4_FAULT_PAUSED pid=%s\n' "$pid"
wait_seen 'ZUNO_M4 IPC_UNAVAILABLE .* code=org.freedesktop.DBus.Error.\(Timeout\|NoReply\)'
kill -CONT "$pid"
printf 'M4_FAULT_RESUMED\n'
wait_seen 'ZUNO_M4 IPC_READY .* revision=24 reduced_motion=0 commits=21'
old=$pid
kill -KILL "$old"
printf 'M4_FAULT_KILLED old_pid=%s\n' "$old"
n=0
while :; do
    pid=$(systemctl show zuno-platform.service -p MainPID --value)
    if [ "$pid" -gt 1 ] && [ "$pid" != "$old" ] && systemctl is-active --quiet zuno-platform.service; then break; fi
    n=$((n+1)); [ "$n" -lt 100 ] || fail restart-timeout
    sleep 0.1
done
printf 'M4_FAULT_RESTARTED pid=%s\n' "$pid"
wait_seen 'ZUNO_M4 IPC_APPLIED .* revision=1 reduced_motion=1 commits=22'
printf 'M4_RECOVERY_READY uptime=%s\n' "$(cut -d ' ' -f 1 /proc/uptime)"
sleep 10
sample M4_RECOVERY
pss recovery
printf 'M4_FINAL_FAILED_UNITS_BEGIN\n'
systemctl --failed --no-legend --no-pager
printf 'M4_FINAL_FAILED_UNITS_END\n'
printf 'M4_FINAL_STATE\n'
runuser -u zuno -- /usr/lib/zunoos/ipc-check get || fail final-read
systemctl show zuno-platform.service -p User -p ActiveState -p NRestarts -p MainPID
printf 'M4_RECOVERY_END\n'
n=0
while systemctl is-active --quiet zuno-session.service; do
    n=$((n+1)); [ "$n" -lt 180 ] || fail logout-timeout
    sleep 0.1
done
sleep 1
printf 'M4_LOGOUT_CHECK_BEGIN\n'
systemctl show zuno-session.service -p ActiveState -p Result -p ExecMainStatus
if pidof weston zuno-settings >/dev/null; then fail residual-app-process; fi
if [ -S /run/zuno/wayland-0 ]; then fail residual-socket; fi
systemctl is-active --quiet zuno-platform.service || fail service-lost-after-logout
journalctl -b -u zuno-session.service --no-pager -o cat
printf 'M4_LOGOUT_CHECK_END\n'
