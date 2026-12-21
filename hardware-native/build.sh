#!/bin/sh
set -eu
src=$1; out=$2
# This OS profile uses a verified 4 KiB ARM64 kernel. Keep W^X and RO data
# separation while avoiding the linker's 64 KiB file-padding boundaries.
link_flags=
case "$(c++ -dumpmachine)" in aarch64*) link_flags='-Wl,-z,max-page-size=4096,-z,separate-code';; esac
mkdir -p "$out"
xml=/usr/share/wayland-protocols/stable/xdg-shell/xdg-shell.xml
wayland-scanner client-header "$xml" "$out/xdg-shell-client-protocol.h"
wayland-scanner private-code "$xml" "$out/xdg-shell-protocol.c"
wayland-scanner client-header "$src/weston-desktop-shell.xml" "$out/desktop-shell-client-protocol.h"
wayland-scanner private-code "$src/weston-desktop-shell.xml" "$out/desktop-shell-protocol.c"
cc -Os -c "$out/desktop-shell-protocol.c" -o "$out/desktop.o" $(pkg-config --cflags wayland-client)
cc -Os -c "$out/xdg-shell-protocol.c" -o "$out/protocol.o" $(pkg-config --cflags wayland-client)
c++ -std=c++20 -Os -flto $link_flags -fPIC -fvisibility=hidden -shared -Wl,-soname,libzuno-accessibility.so -Wall -Wextra -Werror "$src/accessibility.cpp" -o "$out/libzuno-accessibility.so" $(pkg-config --cflags --libs atk-bridge-2.0 atk gobject-2.0)
strip "$out/libzuno-accessibility.so"
c++ -std=c++20 -Os -flto $link_flags -Wall -Wextra -Werror -Wno-missing-field-initializers -I"$out" \
 "$src/session.cpp" "$src/ipc.cpp" "$src/portal.cpp" "$src/control.cpp" "$src/desktop.cpp" "$src/notifications.cpp" "$src/auth.cpp" "$out/protocol.o" "$out/desktop.o" -o "$out/zuno-settings" -L"$out" -Wl,-rpath,/usr/lib/zunoos -lzuno-accessibility $(pkg-config --cflags --libs wayland-client cairo dbus-1 xkbcommon libjpeg pangocairo)
c++ -std=c++20 -Os -flto $link_flags -Wall -Wextra -Werror -I"$out" "$src/probe.cpp" "$out/desktop.o" -o "$out/shell-probe" $(pkg-config --cflags --libs wayland-client)
c++ -std=c++20 -Os -flto $link_flags -Wall -Wextra -Werror "$src/keytrace.cpp" -o "$out/zuno-keytrace"
strip "$out/zuno-keytrace"
strip "$out/zuno-settings" "$out/shell-probe"
file "$out/zuno-settings"
sha256sum "$out/zuno-settings"
