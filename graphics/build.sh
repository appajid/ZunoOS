#!/bin/sh
set -eu
[ "$#" = 2 ] || exit 2
src=$1
out=$2
mkdir -p "$out"
xml=/usr/share/wayland-protocols/stable/xdg-shell/xdg-shell.xml
wayland-scanner client-header "$xml" "$out/xdg-shell-client-protocol.h"
wayland-scanner private-code "$xml" "$out/xdg-shell-protocol.c"
cc -Os -c "$out/xdg-shell-protocol.c" -o "$out/protocol.o" $(pkg-config --cflags wayland-client)
c++ -std=c++20 -Os -flto -Wall -Wextra -Werror -Wno-missing-field-initializers \
  -I"$out" "$src/session.cpp" "$out/protocol.o" -o "$out/zuno-session" \
  $(pkg-config --cflags --libs wayland-client cairo)
strip "$out/zuno-session"
file "$out/zuno-session"
sha256sum "$out/zuno-session"
