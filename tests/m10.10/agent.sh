#!/bin/sh
set -eu
port=/dev/virtio-ports/org.zunoos.test
for i in $(seq 1 60);do [ ! -e "$port" ] || break;sleep 1;done
[ -c "$port" ] || exit 1
exec 3<> "$port"
printf 'M110_AGENT_READY\n'
while IFS= read -r command <&3;do
 case "$command" in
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
