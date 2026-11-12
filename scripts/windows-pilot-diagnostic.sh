#!/bin/sh
for n in 1 2 3 4 5 6; do
 sleep 30
 printf 'M7_PILOT_DIAGNOSTIC sample=%s\n' "$n"
 for p in /proc/[0-9]*; do [ -f "$p/status" ] || continue; if grep -q '^Uid:[[:space:]]*992[[:space:]]' "$p/status"; then cat "$p/status" | head -n 10; tr '\000' ' ' < "$p/cmdline"; printf '\n'; fi; done
 systemctl show zuno-windows-pilot.service -p Result -p ExecMainStatus -p ActiveState
 ls -l /var/lib/zuno-windows/prefix/drive_c/7-Zip 2>/dev/null || true
done
