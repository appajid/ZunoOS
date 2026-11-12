#!/bin/sh
set -eu
src=$1; out=$2
mkdir -p "$out"
xml=/usr/share/wayland-protocols/stable/xdg-shell/xdg-shell.xml
wayland-scanner client-header "$xml" "$out/xdg-shell-client-protocol.h"
wayland-scanner private-code "$xml" "$out/xdg-shell-protocol.c"
cc -Os -c "$out/xdg-shell-protocol.c" -o "$out/protocol.o" $(pkg-config --cflags wayland-client)
c++ -std=c++20 -Os -flto -Wall -Wextra -Werror -Wno-missing-field-initializers -I"$out" \
 "$src/session.cpp" "$src/ipc.cpp" "$out/protocol.o" -o "$out/zuno-settings" $(pkg-config --cflags --libs wayland-client cairo dbus-1)
c++ -std=c++20 -Os -flto -Wall -Wextra -Werror "$src/check.cpp" -o "$out/ipc-check" $(pkg-config --cflags --libs dbus-1)
strip "$out/zuno-settings" "$out/ipc-check"
file "$out/zuno-settings" "$out/ipc-check"
sha256sum "$out/zuno-settings" "$out/ipc-check"
