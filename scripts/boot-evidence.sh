#!/bin/sh
set -eu
export LC_ALL=C
# Timer activation after multi-user.target and Type=simple keep this idle wait
# out of the boot critical path.
tries=0
while [ "$(systemctl show --value -p FinishTimestampMonotonic)" = 0 ]; do
    tries=$((tries + 1)); [ "$tries" -lt 100 ] || exit 1
    sleep 0.1
done
printf '\nZUNOOS_BOOT_OK arch=%s\n' "$(uname -m)"
printf 'kernel=%s\n' "$(uname -r)"
cat /etc/os-release
printf 'READY_UPTIME_SECONDS=%s\n' "$(cut -d ' ' -f 1 /proc/uptime)"
systemctl show multi-user.target -p ActiveEnterTimestampMonotonic
systemctl show -p UserspaceTimestampMonotonic -p FinishTimestampMonotonic
systemd-analyze time
printf 'ZUNOOS_READY\n'
sleep 60
sample=1
while [ "$sample" -le 3 ]; do
    printf 'SAMPLE_BEGIN=%s\nSAMPLE_UPTIME_SECONDS=%s\n' "$sample" "$(cut -d ' ' -f 1 /proc/uptime)"
    cat /proc/meminfo
    cat /proc/stat
    printf 'SAMPLE_END=%s\n' "$sample"
    sample=$((sample + 1))
    [ "$sample" -gt 3 ] || sleep 5
done
    pss=0; mapped=0; skipped=0
    for file in /proc/[0-9]*/smaps_rollup; do
        if value=$(awk '$1 == "Pss:" {print $2}' "$file" 2>/dev/null) && [ -n "$value" ]; then
            pss=$((pss + value)); mapped=$((mapped + 1))
        else
            skipped=$((skipped + 1))
        fi
    done
    printf 'PSS_KIB=%s\nPSS_MAPPED_PROCESSES=%s\nPSS_SKIPPED_PROCESSES=%s\n' "$pss" "$mapped" "$skipped"
printf 'ZUNOOS_SERVICES\n'
systemctl --failed --no-legend --no-pager
printf 'ZUNOOS_BOOT_EVIDENCE_END\n'
