#!/bin/sh
set -eu
port=/dev/virtio-ports/org.zunoos.test
for n in $(seq 1 200);do [ ! -e "$port" ] || break;sleep .1;done
exec 3<>"$port"
echo M12_AGENT_READY
while IFS= read -r cmd <&3;do
 case "$cmd" in
 SYSTEM_PROBE)
  runuser -u zuno -- /state/qa-tools/controls-probe
  runuser -u zuno-app -- /state/qa-tools/controls-probe
  /state/qa-tools/controls-probe
  echo M1410_CONTROLS_BOUNDARY_VERIFIED;;
 CONTROLS_IDLE)
  test "$(systemctl show -p MainPID --value zuno-controls.service)" = 0
  test "$(systemctl is-active zuno-controls.service || :)" = inactive
  echo M1410_CONTROLS_NO_IDLE_DAEMON;;
 BUS_POLICY) if /state/qa-tools/bus-policy.sh;then :;else echo M146_COMMAND_FAILED; journalctl -b -u zuno-session-bus.service --no-pager -n20;fi;;
 LIFECYCLE_CHECK|UNLOCKED_STOP_START|LOCKED_STOP_START|APP_GUARD_DENIAL|LOCKED_CRASH_START)
  op=$cmd;[ "$op" != LIFECYCLE_CHECK ] || op=CHECK
  if /state/qa-tools/lifecycle.sh "$op";then :;else
   echo M145_COMMAND_FAILED=$cmd
   systemctl show zuno-session.service zuno-app.service zuno-session-guard.service -p MainPID -p ActiveState -p SubState -p Result
   journalctl -b -u zuno-session.service -u zuno-session-guard.service --no-pager -n40
  fi;;
 SESSION_RESTART_LOCKED) systemctl restart zuno-session.service;echo M144_LOCKED_RESTART_DONE;;
 SESSION_RESTART_NOW) systemctl restart zuno-session.service;echo M144_QUICK_RESTART_DONE;;
 ISOLATION|RESTART_SESSION|MISSING_ENDPOINT)
  if /state/qa-tools/isolation.sh "$cmd";then :;else
   echo M144_COMMAND_FAILED=$cmd
   systemctl show zuno-app.service zuno-session.service -p MainPID -p ActiveState -p SubState -p Result
   journalctl -b -u zuno-app.service -u zuno-session.service --no-pager -n40
  fi;;
 CHECK|CHECK_FAST)
  test "$(findmnt -n -o SOURCE /state)" = /dev/mapper/zuno-state
  test "$(cat /etc/machine-id)" = "$(cat /state/identity/machine-id)"
  test "$(findmnt -n -o FSTYPE /)" = squashfs
  test -f /state/installation-complete
  test "$(cat /var/lib/zuno-user/update-persistence.txt)" = 'This native user file must survive updates and fallback.'
  test "$(cat /var/lib/zuno-user/m12-private.txt)" = 'M12 encrypted persistence café'
  test "$(stat -c %a /var/lib/zuno-user/m12-private.txt)" = 600
  grep '^root:[!*]' /etc/shadow >/dev/null
  ! grep '^zuno:\$.*ZunoTest42' /etc/shadow >/dev/null
  command -v runuser >/dev/null
  test "$(runuser -u zuno -- id -u)" = 996
  if runuser -u zuno -- test -r /state/identity/shadow;then echo M12_PRIVACY_FAILED;exit 1;fi
  test "$(dpkg-query -W -f='${Version}' zuno-session-bus-policy)" = 0.14.6+qa3
  /state/qa-tools/bus-policy.sh
  test ! -e /usr/lib/zunoos/m9-test-agent
  test ! -e /usr/lib/zunoos/qa
  test "$(systemctl show -p LoadState --value zuno-m9-test.service)" = not-found
  test "$(systemctl show -p FragmentPath --value zuno-m147-observer.service)" = /run/systemd/system/zuno-m147-observer.service
  ! findmnt -rn -t 9p | grep m147tools
  echo M1410_NORMAL_ROOT_WITH_EXTERNAL_QA_VERIFIED
  echo M12_PRIVATE_SHADOW_DENIED
  echo M12_KERNEL_RELEASE=$(uname -r)
  echo M12_PAGE_SIZE=$(getconf PAGESIZE)
  test "$(cat /proc/sys/vm/percpu_pagelist_high_fraction)" = 256
  test "$(dpkg-query -W -f='${Version}' zuno-platform-fixes)" = 0.14.2+qa4
  case "$(modinfo -n virtio_gpu)" in */updates/zuno/virtio-gpu.ko);;*)exit 1;;esac
  cmp /sys/module/virtio_gpu/notes/.note.gnu.build-id /usr/share/zunoos/integration/virtgpu-build-id
  if [ "$(uname -m)" = x86_64 ];then
   cmp /sys/module/lpc_ich/notes/.note.gnu.build-id /usr/share/zunoos/integration/lpc-build-id
   test -e /sys/bus/pci/drivers/lpc_ich/0000:00:1f.0
  fi
  test -f /state/qa-tools/agent.sh
  test "$(systemctl show -p Result --value systemd-sysctl.service)" = success
  test "$(systemctl is-active rauc.service || :)" = inactive
  echo M14_UPDATER_IDLE_NO_DAEMON
  test "$(dpkg-query -W -f='${Version}' zuno-session-isolation)" = 0.14.3+qa1
  test "$(stat -c %a /run/zuno)" = 700
  test "$(stat -c %a /run/zuno-lock)" = 700
  test "$(dpkg-query -W -f='${Version}' zuno-compositor-fixes)" = 0.14.4+qa3
  pid=$(systemctl show -p MainPID --value zuno-session.service)
  grep -F /usr/lib/zunoos/compositor/desktop-shell.so /proc/$pid/maps >/dev/null
  ! grep -E '/usr/lib/[^ ]*/weston/desktop-shell.so' /proc/$pid/maps >/dev/null
  test "$(dpkg-query -W -f='${Version}' zuno-session-lifecycle)" = 0.14.5+qa1
  /state/qa-tools/lifecycle.sh CHECK
  echo M144_PRIVATE_PLUGIN_MAPPED
  echo M143_RUNTIME_MODE_VERIFIED
  echo M14_NORMAL_SLOT_INTEGRATION_VERIFIED
  echo M12_STATE_VERIFIED
  cat /proc/meminfo
  if [ "$cmd" = CHECK ];then for n in 1 2;do head -n1 /proc/stat;sleep 30;head -n1 /proc/stat;done;fi
  echo M12_RESOURCES_END
  cat /etc/machine-id;cat /usr/lib/zunoos/system-version
  /usr/lib/zunoos/zuno-update status
  echo M12_CHECK_END;;
 CHECK_USER)
  test "$(runuser -u zuno -- cat /var/lib/zuno-user/m12-user-note.txt)" = 'Created before signed update'
  test "$(stat -c %a /var/lib/zuno-user/m12-user-note.txt)" = 600
  test "$(stat -c %u /var/lib/zuno-user/m12-user-note.txt)" = 996
  echo M12_USER_FILE_VERIFIED;;
 SNAP_USER)
  echo M12_USER_SNAPSHOT_BEGIN
  find /var/lib/zuno-user -mindepth 1 -exec sh -c '
   for p do
    type=other;hash=-
    if [ ! -L "$p" ];then
     if [ -f "$p" ];then type=file;hash=$(sha256sum < "$p" | cut -d" " -f1)
     elif [ -d "$p" ];then type=directory;fi
    fi
    meta=$(stat -c "%a %u %g" -- "$p")
    name=$(printf "%s" "${p#/var/lib/zuno-user/}" | base64 -w0)
    printf "M12_TREE %s %s %s %s\n" "$type" "$meta" "$hash" "$name"
   done' sh {} +
  sync
  echo M12_USER_SNAPSHOT_END;;
 UPDATE) /usr/lib/zunoos/zuno-update stage v2.raucb;sync;systemctl reboot;;
 MISSING)
  set +e;/usr/lib/zunoos/zuno-update stage absent.raucb;rc=$?;set -e
  test "$rc" = 1;echo M142_MISSING_REFUSED;;
 UPDATE_ASYNC)
  (set +e;/usr/lib/zunoos/zuno-update stage v2.raucb;rc=$?;echo M142_CALLER_EXIT=$rc) &;;
 STALL)
  pid=$(systemctl show -p MainPID --value rauc.service);test "$pid" -gt 1;kill -STOP "$pid";echo M142_RAUC_STOPPED;;
 CONTINUE)
  pid=$(systemctl show -p MainPID --value rauc.service);test "$pid" -gt 1;kill -CONT "$pid";echo M142_RAUC_CONTINUED;;
 BUSY)
  before=$(sha256sum /state/rauc/local-candidate.raucb)
  set +e;/usr/lib/zunoos/zuno-update stage v2.raucb;rc=$?;set -e
  test "$rc" = 1;test "$before" = "$(sha256sum /state/rauc/local-candidate.raucb)";echo M142_BUSY_REFUSED_UNCHANGED;;
 STATUS)
  set +e;/usr/lib/zunoos/zuno-update stage-status;rc=$?;set -e;echo M142_STATUS_EXIT=$rc;;
 INTERRUPT)
  systemctl kill --kill-whom=all --signal=KILL zuno-update-install.service
  echo M142_WORKER_INTERRUPTED;;
 IDLE)
  busctl get-property de.pengutronix.rauc / de.pengutronix.rauc.Installer Operation
  echo M142_IDLE_END;;
 RECEIPT)
  cat /state/rauc/update-receipt;systemctl show zuno-update-install.service -p ActiveState -p MemoryCurrent -p MemoryPeak;echo M142_RECEIPT_END;;
 REBOOT) sync;systemctl reboot;;
 BADBOOT) /usr/lib/zunoos/zuno-update stage badboot.raucb;sync;systemctl reboot;;
 RELOAD)
  systemctl stop zuno-app.service zuno-session.service
  modprobe -r virtio_gpu
  test ! -e /sys/module/virtio_gpu
  modprobe virtio_gpu
  cmp /sys/module/virtio_gpu/notes/.note.gnu.build-id /usr/share/zunoos/integration/virtgpu-build-id
  systemctl start zuno-session.service
  echo M14_MODULE_RELOAD_VERIFIED;;
 POWEROFF) sync;systemctl poweroff;;
 *) echo M12_UNKNOWN_COMMAND;exit 64;;
 esac
done
