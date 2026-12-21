#!/bin/sh
set -eu
r=$(mktemp -d);L=$(losetup --find --show --read-only build/m11-candidate-r5-arm64/rootfs.ext4)
t=$(mktemp -d)
cleanup(){ for d in "$r/proc" "$r/dev" "$r/tmp" "$r";do mountpoint -q "$d" && umount "$d" || :;done;losetup -d "$L";rmdir "$r";echo "Diagnostic scratch preserved at $t";};trap cleanup EXIT
mount -o ro,noload "$L" "$r";mount --bind "$t" "$r/tmp";chmod 1777 "$t";mount --bind /dev "$r/dev";mount -t proc proc "$r/proc"
chroot "$r" runuser -u zuno-notepad -- env HOME=/tmp WINEPREFIX=/tmp/debug-prefix WINEARCH=win64 WINEDEBUG=+module,+seh,+unwind WINEDLLOVERRIDES=mscoree,mshtml,winemenubuilder.exe=d /usr/bin/timeout -k 5 20 /usr/lib/wine/wine64 wineboot.exe --init || status=$?
echo "M11_DIAGNOSTIC_EXIT=${status:-0}"
