#!/bin/sh
# Root test collector, not part of the compositor or application trust domain.
set -eu
export LC_ALL=C
printf 'M3_GUEST arch=%s\n' "$(uname -m)"
tries=0
until journalctl -b -u zuno-session.service --no-pager -o cat | grep -q 'ZUNO_M3 FRAME '; do
    tries=$((tries+1))
    if [ "$tries" -gt 120 ]; then
        ls -l /dev/dri 2>/dev/null || true
        dmesg | grep -E 'drm|virtio|gpu' || true
        cat /run/zuno/weston.log 2>/dev/null || true
        journalctl -b -u zuno-session.service --no-pager -o cat
        printf 'M3_ERROR readiness-timeout\n'; exit 1
    fi
    sleep 1
done
printf 'M3_READY uptime=%s\n' "$(cut -d ' ' -f 1 /proc/uptime)"
systemctl show zuno-session.service -p User -p Group -p MainPID -p ActiveState -p Result
sleep 60
i=1
while [ "$i" -le 3 ]; do
    printf 'M3_SAMPLE_BEGIN=%s uptime=%s\n' "$i" "$(cut -d ' ' -f 1 /proc/uptime)"
    cat /proc/meminfo /proc/stat
    printf 'M3_SAMPLE_END=%s\n' "$i"
    i=$((i+1)); [ "$i" -gt 3 ] || sleep 5
done
pss=0
for f in /proc/[0-9]*/smaps_rollup; do
    v=$(awk '$1=="Pss:"{print $2}' "$f" 2>/dev/null) || continue
    pss=$((pss+${v:-0}))
done
printf 'M3_PSS_KIB=%s\n' "$pss"
for name in weston zuno-session seatd; do
    for pid in $(pidof "$name" || true); do
        printf 'M3_PROCESS name=%s pid=%s\n' "$name" "$pid"
        grep -E '^(Uid|Gid|VmRSS|VmSize|Threads):' "/proc/$pid/status"
        cat "/proc/$pid/smaps_rollup"
    done
done
printf 'M3_FAILED_UNITS_BEGIN\n'
systemctl --failed --no-legend --no-pager
printf 'M3_FAILED_UNITS_END\n'
printf 'M3_IDLE_END\n'
if grep -qw zuno.m3=fault /proc/cmdline; then
    pid=$(systemctl show zuno-session.service -p MainPID --value)
    [ "$pid" -gt 1 ]
    printf 'M3_FAULT_INJECT compositor-sigkill\n'
    kill -KILL "$pid"
else
    tries=0
    until journalctl -b -u zuno-session.service --no-pager -o cat | grep -q ' actions=21$'; do
        tries=$((tries+1)); [ "$tries" -lt 120 ] || { printf 'M3_ERROR input-timeout\n'; exit 1; }
        sleep 1
    done
    printf 'M3_WARM_READY uptime=%s\n' "$(cut -d ' ' -f 1 /proc/uptime)"
    sleep 10
    i=1
    while [ "$i" -le 3 ]; do
        printf 'M3_WARM_SAMPLE_BEGIN=%s uptime=%s\n' "$i" "$(cut -d ' ' -f 1 /proc/uptime)"
        cat /proc/meminfo /proc/stat
        printf 'M3_WARM_SAMPLE_END=%s\n' "$i"
        i=$((i+1)); [ "$i" -gt 3 ] || sleep 5
    done
    printf 'M3_POST_INPUT_END\n'
fi
tries=0
while systemctl is-active --quiet zuno-session.service; do
    tries=$((tries+1)); [ "$tries" -lt 120 ] || { printf 'M3_ERROR logout-timeout\n'; exit 1; }
    sleep 1
done
sleep 2
printf 'M3_LOGOUT_CHECK_BEGIN\n'
systemctl show zuno-session.service -p ActiveState -p Result -p ExecMainStatus
if pidof weston zuno-session >/dev/null; then printf 'M3_ERROR residual-process\n'; exit 1; fi
if [ -S /run/zuno/wayland-0 ]; then printf 'M3_ERROR residual-socket\n'; exit 1; fi
journalctl -b -u zuno-session.service --no-pager -o cat
cat /run/zuno/weston.log 2>/dev/null || true
printf 'M3_LOGOUT_CHECK_END\n'
