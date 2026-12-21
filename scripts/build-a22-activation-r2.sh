#!/bin/bash
set -euo pipefail
cd /mnt/zuno
for a in arm64 amd64;do
 sdk=/var/tmp/zuno-compiler.m4-$a
 for n in dev proc sys;do mountpoint -q "$sdk/$n" || mount --bind /$n "$sdk/$n";done
 src=$sdk/src-weston-a22-r2;test ! -e "$src";cp -a "$sdk/src-weston-m144-r3" "$src"
 mkdir "$sdk/out-weston-a22-r2"
 chroot "$sdk" sh -c 'cd /src-weston-a22-r2 && cc -shared -fPIC -Os -Wall -Wextra -Wno-unused-parameter -Wl,-z,max-page-size=4096,-z,separate-code -I. -Idesktop-shell desktop-shell/shell.c desktop-shell/input-panel.c desktop-shell/desktop-protocol.c desktop-shell/input-protocol.c -o /out-weston-a22-r2/before.so $(pkg-config --cflags --libs weston libweston-14) -lm && strip /out-weston-a22-r2/before.so'
 cmp "$sdk/out-weston-a22-r2/before.so" build/a22-r6-$a/desktop-shell.so
 python3 compositor/patch-activation-a22-r2.py "$src"
 chroot "$sdk" sh -c 'cd /src-weston-a22-r2 && cc -shared -fPIC -Os -Wall -Wextra -Wno-unused-parameter -Wl,-z,max-page-size=4096,-z,separate-code -I. -Idesktop-shell desktop-shell/shell.c desktop-shell/input-panel.c desktop-shell/desktop-protocol.c desktop-shell/input-protocol.c -o /out-weston-a22-r2/desktop-shell.so $(pkg-config --cflags --libs weston libweston-14) -lm && strip /out-weston-a22-r2/desktop-shell.so'
 d=build/a22-native-r12-$a;mkdir "$d"
 for n in zuno-settings session-owner session-resources zuno-controls zuno-app-runtime;do cp build/a22-native-r10-$a/$n "$d/$n";cmp build/a22-native-r10-$a/$n "$d/$n";done
 cp "$sdk/out-weston-a22-r2/desktop-shell.so" "$d/desktop-shell.so"
 cp "$src/desktop-shell/shell.c" evidence/a2.2-r8/$a-shell-after.c
 diff -u "$sdk/src-weston-m144-r3/desktop-shell/shell.c" "$src/desktop-shell/shell.c" > evidence/a2.2-r8/$a-activation.diff || test "$?" = 1
 echo 0 > evidence/a2.2-r8/$a-native.exit
done
echo A22_ACTIVATION_NATIVE_PASS
