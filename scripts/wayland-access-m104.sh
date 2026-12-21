#!/bin/sh
# Startup-only guard. Systemd calls with fixed defaults; root-only arguments support isolated tests.
set -eu
[ "$(id -u)" = 0 ] || exit 1
runtime=${1:-/run/zuno}
limit=${2:-1800}
pid=${3:-$(systemctl show zuno-session.service --property=MainPID --value)}
group=${4:-zuno-app}
case "$runtime" in /*) ;; *) echo M104_WAYLAND_BAD_DIRECTORY >&2;exit 1;;esac
[ -d "$runtime" ] && [ ! -L "$runtime" ] || exit 1
case "$limit:$pid" in *[!0-9:]*|:*|*:) echo M104_WAYLAND_BAD_ARGUMENT >&2;exit 1;;esac
[ "$limit" -ge 1 ] && [ "$limit" -le 1800 ] && [ "$pid" -gt 1 ] || exit 1
n=0
while :;do
 kill -0 "$pid" 2>/dev/null || { echo M104_COMPOSITOR_EXITED >&2;exit 1; }
 [ ! -L "$runtime/wayland-0" ] || { echo M104_WAYLAND_SYMLINK_REJECTED >&2;exit 1; }
 [ ! -S "$runtime/wayland-0" ] || break
 n=$((n+1));[ "$n" -lt "$limit" ] || { echo M104_WAYLAND_SOCKET_TIMEOUT >&2;exit 1; }
 sleep .05
done
chgrp -h "$group" "$runtime/wayland-0"
chmod 660 "$runtime/wayland-0"
printf 'M104_WAYLAND_SOCKET_READY checks=%s\n' "$n"
