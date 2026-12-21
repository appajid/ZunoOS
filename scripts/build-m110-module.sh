#!/bin/sh
set -eu
arch=$1;sdk=/var/tmp/zuno-compiler.m4-$arch
src='/Volumes/Macintosh HD2/ZunoOS/work/m10-final-source'
mkdir -p "$sdk/src-weston-m110" "$sdk/out-m110"
tar --no-same-owner -xf "$src/weston.tar.xz" -C "$sdk/src-weston-m110" --strip-components=1
python3 compositor/patch-lock.py "$sdk/src-weston-m110"
cat > "$sdk/src-weston-m110/config.h" <<'CONFIG'
#define _GNU_SOURCE 1
#define WESTON_SHELL_CLIENT "/usr/lib/zunoos/zuno-shell"
#define HAVE_MEMFD_CREATE 1
#define HAVE_MKOSTEMP 1
#define PACKAGE_VERSION "14.0.2"
CONFIG
chroot "$sdk" sh -c '
set -eu
cd /src-weston-m110
wayland-scanner server-header protocol/weston-desktop-shell.xml desktop-shell/weston-desktop-shell-server-protocol.h
wayland-scanner private-code protocol/weston-desktop-shell.xml desktop-shell/desktop-protocol.c
wayland-scanner server-header /usr/share/wayland-protocols/unstable/input-method/input-method-unstable-v1.xml desktop-shell/input-method-unstable-v1-server-protocol.h
wayland-scanner private-code /usr/share/wayland-protocols/unstable/input-method/input-method-unstable-v1.xml desktop-shell/input-protocol.c
cc -shared -fPIC -Os -Wall -Wextra -Wno-unused-parameter -I. -Idesktop-shell desktop-shell/shell.c desktop-shell/input-panel.c desktop-shell/desktop-protocol.c desktop-shell/input-protocol.c -o /out-m110/desktop-shell.so $(pkg-config --cflags --libs weston libweston-14) -lm
strip /out-m110/desktop-shell.so
link=;case "$(c++ -dumpmachine)" in aarch64*)link="-Wl,-z,max-page-size=4096,-z,separate-code";;esac
c++ -std=c++20 -Os $link -Wall -Wextra -Werror /src-auth-m110/unlock.cpp -lpam -o /out-m110/zuno-unlock
strip /out-m110/zuno-unlock
'
mkdir -p "build/m10.10-$arch"
cp "$sdk/out-m110/desktop-shell.so" "$sdk/out-m110/zuno-unlock" "build/m10.10-$arch/"
