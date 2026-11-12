#!/bin/sh
set -eu
src=$1; out=$2
mkdir -p "$out"
xml=/usr/share/wayland-protocols/stable/xdg-shell/xdg-shell.xml
wayland-scanner client-header "$xml" "$out/xdg-shell-client-protocol.h"
wayland-scanner private-code "$xml" "$out/xdg-shell-protocol.c"
wayland-scanner client-header "$src/weston-desktop-shell.xml" "$out/desktop-shell-client-protocol.h"
wayland-scanner private-code "$src/weston-desktop-shell.xml" "$out/desktop-shell-protocol.c"
cc -Os -c "$out/desktop-shell-protocol.c" -o "$out/desktop.o" $(pkg-config --cflags wayland-client)
cc -Os -c "$out/xdg-shell-protocol.c" -o "$out/protocol.o" $(pkg-config --cflags wayland-client)
c++ -std=c++20 -Os -flto -Wall -Wextra -Werror -Wno-missing-field-initializers -I"$out" \
 "$src/session.cpp" "$src/ipc.cpp" "$src/portal.cpp" "$src/control.cpp" "$out/protocol.o" "$out/desktop.o" -o "$out/zuno-settings" $(pkg-config --cflags --libs wayland-client cairo dbus-1)
c++ -std=c++20 -Os -flto -Wall -Wextra -Werror -I"$out" "$src/probe.cpp" "$out/desktop.o" -o "$out/shell-probe" $(pkg-config --cflags --libs wayland-client)
strip "$out/zuno-settings" "$out/shell-probe"
file "$out/zuno-settings"
sha256sum "$out/zuno-settings"
