#!/bin/sh
set -eu
port=/dev/virtio-ports/org.zunoos.test
for i in $(seq 1 60);do [ ! -e "$port" ] || break;sleep 1;done
[ -c "$port" ] || exit 1
exec 3<> "$port"
printf 'M110_AGENT_READY\nM11_AGENT_READY\n'
while IFS= read -r command <&3;do
 case "$command" in
 PREPARE|LAUNCH|REOPEN|REMOVE) task=$(printf '%s' "$command" | tr A-Z a-z);systemctl start --no-block "zuno-notepad@$task.service";;
 APP_RESOURCES)
  echo M11_RESOURCES_BEGIN;cat /proc/uptime /proc/meminfo /proc/stat
  for dir in /proc/[0-9]*;do
   uid=$(awk '/^Uid:/{print $2}' "$dir/status" 2>/dev/null || :);[ "$uid" = 985 ] || continue
   printf 'M11_PROCESS pid=%s uid=%s\n' "${dir##*/}" "$uid";printf 'M11_PROCSTAT %s\n' "$(cat "$dir/stat" 2>/dev/null || :)";printf 'M11_TIMERSLACK pid=%s ns=%s\n' "${dir##*/}" "$(cat "$dir/timerslack_ns" 2>/dev/null || :)";grep '^Pss:' "$dir/smaps_rollup" 2>/dev/null || :
   grep -q winewayland "$dir/maps" 2>/dev/null && echo M11_WINE_WAYLAND_MAPPED || :
  done
  for pid in $(pidof weston zuno-shell || :);do printf 'M11_NATIVE_PROCSTAT ';cat "/proc/$pid/stat" 2>/dev/null || :;done
  echo M11_RESOURCES_END;;
 APP_VERIFY)
  test ! -e /var/lib/zuno-notepad/prefix/dosdevices/z: && echo M11_Z_ABSENT
  runuser -u zuno-notepad -- test -r /var/lib/zuno-user/entry-000.txt && echo M11_PRIVACY_FAIL || echo M11_NATIVE_DOCUMENT_DENIED
  if [ -f /var/lib/zuno-notepad/work/saved-note.txt ];then echo M11_SAVED_FILE;sha256sum /var/lib/zuno-notepad/work/saved-note.txt;fi;;
 APP_IDLE)
  IFS= read -r before_up < /proc/uptime;IFS= read -r before_cpu < /proc/stat
  sleep 30
  IFS= read -r after_cpu < /proc/stat;IFS= read -r after_up < /proc/uptime
  printf 'M11_IDLE_CPU_BEGIN\n%s\n%s\nM11_IDLE_UPTIME before=%s after=%s\nM11_IDLE_CPU_END\n' "$before_cpu" "$after_cpu" "$before_up" "$after_up";;
 APP_FOOTPRINT) echo M11_FOOTPRINT_BEGIN;for p in /var/lib/zuno-notepad/prefix /var/lib/zuno-notepad/work /usr/share/zunoos/compat/notepad;do if [ -d "$p" ];then du -sx --block-size=1 "$p";else printf '0 %s\n' "$p";fi;done;echo M11_FOOTPRINT_END;;
 APP_DIAGNOSTICS) systemctl --no-pager --full status 'zuno-notepad@*' || :;journalctl -b --no-pager -u 'zuno-notepad@*' -n150 || :;;
 A11Y_HOME|A11Y_SETTINGS|A11Y_FILE) mode=$(printf '%s' "$command" | cut -d_ -f2 | tr A-Z a-z);runuser -u zuno -- env DBUS_SESSION_BUS_ADDRESS=unix:path=/run/zuno-bus/bus AT_SPI_BUS_ADDRESS=unix:path=/run/zuno-a11y/bus /usr/lib/zunoos/m110-a11y-gui "$mode";;
 A11Y_LOCK_WATCH) runuser -u zuno -- env DBUS_SESSION_BUS_ADDRESS=unix:path=/run/zuno-bus/bus AT_SPI_BUS_ADDRESS=unix:path=/run/zuno-a11y/bus /usr/lib/zunoos/m110-a11y-gui lock-watch & ;;
 A11Y_PRIVACY) runuser -u zuno-app -- /usr/lib/zunoos/m110-a11y-denied;;
 RESOURCES) for dir in /proc/[0-9]*;do [ -r "$dir/comm" ] || continue;name=$(cat "$dir/comm");case "$name" in dbus-daemon|at-spi2-registr*|zuno-accessibil*) printf 'M110_RESIDENT name=%s pid=%s\n' "$name" "${dir##*/}";cat "$dir/smaps_rollup";;esac;done;printf 'M110_RESOURCES_DONE\n';;
 NOTIFY) runuser -u zuno-app -- env DBUS_SESSION_BUS_ADDRESS=unix:path=/run/zuno-bus/bus /usr/lib/zunoos/m109-notify-test;;
 KILL_SHELL) kill -KILL "$(pidof zuno-shell)";printf 'M110_AGENT_SHELL_KILLED\n';;
 RESTART_COMPOSITOR) systemctl restart zuno-session.service;printf 'M110_AGENT_COMPOSITOR_RESTARTED\n';;
 DIAGNOSTICS) journalctl -b -u zuno-session.service -u zuno-session-bus.service -u zuno-unlock@* --no-pager | tail -80;;
 AUDIT_SECURITY) 
  if grep -R -- '--autologin root' /etc/systemd/system;then echo M110_AUTOLOGIN_FAIL;else echo M110_NO_ROOT_AUTOLOGIN;fi
  if runuser -u zuno-app -- test -r /etc/shadow;then echo M110_SHADOW_FAIL;else echo M110_SHADOW_PRIVATE;fi
  if runuser -u zuno-app -- test -w /run/zuno-lock;then echo M110_MARKER_FAIL;else echo M110_MARKER_PRIVATE;fi
  systemctl show zuno-session-bus.service -p MemoryCurrent -p TasksCurrent
  if systemctl is-enabled zuno-hardware-menu.service 2>/dev/null | grep -qx masked;then echo M110_DIAGNOSTIC_MENU_MASKED;else echo M110_MENU_FAIL;fi
  printf 'M110_SECURITY_AUDIT_DONE\n';;
 POWEROFF) printf 'M110_AGENT_POWEROFF\n';systemctl poweroff;;
 *) printf 'M110_AGENT_REJECTED\n';;
 esac
done
