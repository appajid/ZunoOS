#!/bin/sh
# Fixed commands for disposable QEMU qualification only.
set -eu
P=/state/inbox/m13-probe
case "$(uname -m)" in x86_64) port=/dev/ttyS1;/usr/bin/stty -F "$port" raw -echo clocal;;aarch64) port=/dev/virtio-ports/org.zunoos.test;;*)exit 64;;esac
exec 3<>"$port"
echo M13_AGENT_READY
verify(){
 test "$(findmnt -n -o SOURCE /state)" = /dev/mapper/zuno-state
 test "$(findmnt -n -o FSTYPE /)" = squashfs
 test "$(cat /etc/machine-id)" = "$(cat /state/identity/machine-id)"
 test "$(cat /var/lib/zuno-user/m12-private.txt)" = 'M12 encrypted persistence café'
 test "$(stat -c %a /var/lib/zuno-user/m12-private.txt)" = 600
 if runuser -u zuno -- test -r /state/identity/shadow;then exit 1;fi
 test "$(uname -r)" = 7.3.4-zuno-m12
 cmp /sys/module/virtio_gpu/notes/.note.gnu.build-id /state/inbox/virtgpu-build-id
 cmp /etc/systemd/system/zuno-resume.service /state/inbox/zuno-resume-native.service
 if [ "$(uname -m)" = x86_64 ];then
  printf '\004\000\000\000\024\000\000\000\003\000\000\000\107\116\125\000\056\046\144\235\101\312\046\230\322\172\102\111\204\046\352\246\064\203\220\121' | cmp - /sys/module/lpc_ich/notes/.note.gnu.build-id
  test "$(cat /sys/class/dmi/id/sys_vendor)" = QEMU
  test -e /sys/bus/pci/drivers/lpc_ich/0000:00:1f.0
  echo M13_LPC_DRIVER_BOUND_VERIFIED
 fi
 cmp /etc/systemd/journald.conf.d/m9.conf /state/inbox/zuno-journal-budget.conf
 echo M13_JOURNAL_BUDGET_VERIFIED
 echo M13_NATIVE_RESUME_POLICY_VERIFIED
 echo M13_DRIVER_BUILD_ID_VERIFIED
 echo M13_STATE_VERIFIED
}
while :;do
while IFS= read -r cmd <&3;do
 echo M13_COMMAND_RECEIVED
 case "$cmd" in
 PING) verify;;
 RESUME_CHECK)
  /usr/lib/zunoos/zuno-wifi-recovery prepare
  systemctl start zuno-resume.service
  test "$(systemctl show -p Result --value zuno-resume.service)" = success
  /usr/bin/du -sk /run/log/journal
  echo M13_NATIVE_RESUME_UNIT_VERIFIED;;
 RESUME_STATUS)
  for n in $(seq 1 150);do state=$(systemctl show -p ActiveState --value zuno-resume.service);[ "$state" = activating ]||break;sleep .2;done
  test "$(systemctl show -p Result --value zuno-resume.service)" = success
  echo M13_POST_WAKE_NATIVE_RESUME_UNIT_VERIFIED;;
 ALLOCATOR_BOUND)
  echo 256 > /proc/sys/vm/percpu_pagelist_high_fraction
  test "$(cat /proc/sys/vm/percpu_pagelist_high_fraction)" = 256
  echo M13_ALLOCATOR_CACHE_BOUND;;
 DIAG)
  systemctl show systemd-suspend.service suspend.target sleep.target zuno-resume.service -p Id -p ActiveState -p SubState -p Result
  journalctl -b -u systemd-suspend.service -u zuno-resume.service --no-pager -n 35
  cat /proc/meminfo
  cat /proc/zoneinfo
  cat /proc/buddyinfo
  cat /proc/sys/vm/percpu_pagelist_high_fraction
  for f in /proc/[0-9]*/status;do echo M13_PROCESS "$f";cat "$f";done
  "$P" sample
  echo M13_DIAG_END;;
 CAP)
  printf 'M13_POWER_STATE=';cat /sys/power/state
  printf 'M13_MEM_SLEEP=';cat /sys/power/mem_sleep 2>/dev/null||:
  echo M13_PAGE_SIZE=$(getconf PAGESIZE);;
 SAMPLE)
  "$P" sample
  while read -r name value rest;do case "$name" in MemFree:|Cached:|Shmem:|Slab:|SReclaimable:|SUnreclaim:|AnonPages:|Unevictable:|KernelStack:|PageTables:) echo M13_DETAIL "$name" "$value";;esac;done < /proc/meminfo
  echo M13_JOURNAL_USAGE_KIB
  /usr/bin/du -sk /run/log/journal;;
 FILES)
  verify
  test "$(cat /var/lib/zuno-user/m13-renamed.txt)" = 'M13 reliability persistence'
  test "$(cat /var/lib/zuno-user/m13-pressure.txt)" = 'Saved under memory pressure'
  test ! -e /var/lib/zuno-user/m13-trash.txt
  item=$(find /var/lib/zuno-user/.Trash -type f -name '*-m13-trash.txt')
  test "$(printf '%s\n' "$item"|wc -l)" = 1
  test "$(cat "$item")" = 'Temporary M13 note'
  for f in /var/lib/zuno-user/m13-renamed.txt /var/lib/zuno-user/m13-pressure.txt "$item";do test "$(stat -c %a "$f")" = 600;test "$(stat -c %u "$f")" = 996;done
  echo M13_FILES_VERIFIED;;
 IPC)
  runuser -u zuno -- "$P" ipc reject 100
  runuser -u zuno -- "$P" ipc status 1;;
 PRESSURE_START)
  systemd-run --quiet --unit=zuno-m13-pressure -p User=zuno -p MemoryMax=704M -p MemorySwapMax=0 -p RuntimeMaxSec=150 -p StandardOutput=journal+console -p StandardError=journal+console "$P" pressure 600;;
 PRESSURE_INFO)
  systemctl show zuno-m13-pressure.service -p MainPID -p MemoryCurrent -p MemoryPeak -p MemoryMax -p Result
  "$P" sample;;
 PRESSURE_STOP)
  systemctl stop zuno-m13-pressure.service
  test "$(systemctl show -p Result --value zuno-m13-pressure.service)" = success;;
 OOM)
  systemd-run --quiet --unit=zuno-m13-oom -p User=zuno -p MemoryMax=96M -p MemorySwapMax=0 -p OOMPolicy=stop -p StandardOutput=journal+console -p StandardError=journal+console "$P" pressure 256
  for n in $(seq 1 120);do systemctl is-active --quiet zuno-m13-oom.service||break;sleep .2;done
  systemctl show zuno-m13-oom.service -p MainPID -p Result -p ExecMainStatus -p MemoryPeak -p MemoryMax
  test "$(systemctl show -p Result --value zuno-m13-oom.service)" = oom-kill
  echo M13_CONTAINED_OOM_VERIFIED
  systemctl reset-failed zuno-m13-oom.service;;
 BROKER)
  for n in 1 2 3;do
   runuser -u zuno -- "$P" ipc status 1
   old=$(systemctl show -p MainPID --value zuno-controls.service);test "$old" -gt 0
   systemctl kill -s KILL zuno-controls.service;sleep 1
   runuser -u zuno -- "$P" ipc status 1
   new=$(systemctl show -p MainPID --value zuno-controls.service);test "$new" -gt 0;test "$new" != "$old"
   echo M13_BROKER_RECOVERED cycle=$n old=$old new=$new;sleep 1
  done;;
 SETTINGS_KILL)
  old=$(systemctl show -p MainPID --value zuno-app.service);test "$old" -gt 0
  systemctl kill -s KILL zuno-app.service
  echo M13_SETTINGS_KILLED pid=$old;;
 SUSPEND)
  grep -qw deep /sys/power/mem_sleep
  echo deep > /sys/power/mem_sleep
  echo M13_GUEST_SUSPEND_REQUEST
  systemctl suspend
  echo M13_GUEST_SUSPEND_RETURN;;
 FINAL)
  verify
  systemctl --failed --no-legend --plain
  echo M13_FINAL_HEALTH;;
 REBOOT) sync;systemctl reboot;;
 POWEROFF) sync;systemctl poweroff;;
 *) echo M13_COMMAND_REJECTED;exit 64;;
 esac
 echo M13_DONE command=$cmd
done
exec 3>&-
sleep 1
exec 3<>"$port"
echo M13_DIAGNOSTIC_PORT_REOPENED
done
