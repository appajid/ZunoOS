#!/bin/bash
set -euo pipefail
cd /mnt/zuno
sdk=/var/tmp/zuno-compiler.m4-arm64
for n in dev proc sys;do mountpoint -q "$sdk/$n" || mount --bind /$n "$sdk/$n";done
mkdir "$sdk/out-a22-compositor-symbols-r1"
chroot "$sdk" sh -c 'cd /src-weston-m144-r3 && cc -shared -fPIC -Os -Wall -Wextra -Wno-unused-parameter -Wl,-z,max-page-size=4096,-z,separate-code -I. -Idesktop-shell desktop-shell/shell.c desktop-shell/input-panel.c desktop-shell/desktop-protocol.c desktop-shell/input-protocol.c -o /out-a22-compositor-symbols-r1/desktop-shell.so $(pkg-config --cflags --libs weston libweston-14) -lm'
cp "$sdk/out-a22-compositor-symbols-r1/desktop-shell.so" "$sdk/out-a22-compositor-symbols-r1/stripped.so"
chroot "$sdk" strip /out-a22-compositor-symbols-r1/stripped.so
cmp "$sdk/out-a22-compositor-symbols-r1/stripped.so" build/a22-r6-arm64/desktop-shell.so
E=evidence/a2.2-compositor-diag-r1
sha256sum "$sdk/out-a22-compositor-symbols-r1/stripped.so" build/a22-r6-arm64/desktop-shell.so > "$E/matching-symbol-binary.sha256"
chroot "$sdk" nm -n /out-a22-compositor-symbols-r1/desktop-shell.so > "$E/module-symbols.txt"
chroot "$sdk" objdump -d --start-address=0x8c80 --stop-address=0x8dc0 /out-a22-compositor-symbols-r1/desktop-shell.so > "$E/module-call-site.txt"
chroot "$sdk" objdump -d --start-address=0xad70 --stop-address=0xae40 /out-a22-compositor-symbols-r1/desktop-shell.so > "$E/module-caller.txt"
chroot "$sdk" nm -D -n /usr/lib/aarch64-linux-gnu/libweston-14.so.0 > "$E/libweston-symbols.txt"
chroot "$sdk" objdump -d --start-address=0x48860 --stop-address=0x48940 /usr/lib/aarch64-linux-gnu/libweston-14.so.0 > "$E/libweston-fault.txt"
sha256sum "$sdk/usr/lib/aarch64-linux-gnu/libweston-14.so.0.0.2" > "$E/sdk-libweston.sha256"
cp "$sdk/src-weston-m144-r3/desktop-shell/"{shell.c,shell.h} "$E/"
echo A22_MATCHED_SYMBOLS_EXPORTED
