#!/bin/bash
set -euo pipefail
a=$1;sdk=/var/tmp/zuno-compiler.m4-$a;src=$sdk/src-weston-m144-r2
for n in dev proc sys;do mountpoint -q "$sdk/$n" || mount --bind /$n "$sdk/$n";done
test ! -e "$src";cp -a "$sdk/src-weston-m110" "$src"
python3 compositor/patch-teardown-m144-r2.py "$src"
mkdir "$sdk/out-m144-r2"
chroot "$sdk" sh -c 'cd /src-weston-m144-r2 && cc -shared -fPIC -Os -Wall -Wextra -Wno-unused-parameter -Wl,-z,max-page-size=4096,-z,separate-code -I. -Idesktop-shell desktop-shell/shell.c desktop-shell/input-panel.c desktop-shell/desktop-protocol.c desktop-shell/input-protocol.c -o /out-m144-r2/desktop-shell.so $(pkg-config --cflags --libs weston libweston-14) -lm && strip /out-m144-r2/desktop-shell.so'
install -m755 "$sdk/out-m144-r2/desktop-shell.so" build/m144-r2-$a/desktop-shell.so
chroot "$sdk" readelf -W -l /out-m144-r2/desktop-shell.so > evidence/m14.4-r2/$a-module-elf.txt
