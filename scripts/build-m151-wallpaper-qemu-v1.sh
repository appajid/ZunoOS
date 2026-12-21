#!/bin/bash
set -euo pipefail
a=$1;E=evidence/m15.1-wallpaper-library-v1;D=build/m151-wallpaper-library-v1-$a;sdk=/var/tmp/zuno-compiler.m4-$a
[ "$(cat "$E/$a-native.exit")" = 0 ]
mkdir "$D"
src=$sdk/src-m151-wallpaper-library-v1;out=$sdk/out-m151-wallpaper-library-v1
if [ "$a" = amd64 ];then src=$sdk/src-m151-wallpaper-library-v1r2;out=$sdk/out-m151-wallpaper-library-v1r2;fi
for f in desktop.cpp desktop.hpp session.cpp skin.hpp wallpapers.hpp build.sh;do cmp "hardware-native/$f" "$src/hardware-native/$f";done
r=/var/tmp/zuno-wallpaper-root-v1-$a;[ ! -e "$r" ]
unsquashfs -no-progress -processors 2 -d "$r" build/m1410-r2-$a/root-v1.squashfs > "$E/$a-root-extract.log" 2>&1
for f in usr/lib/zunoos/zuno-shell usr/lib/zunoos/zuno-picker usr/lib/zunoos/settings/zuno-settings usr/share/zuno/sample-bundle/zuno-settings;do rm -f "$r/$f";install -m755 "$out/product/zuno-settings" "$r/$f";done
hash=$(sha256sum "$out/product/zuno-settings" | cut -d' ' -f1)
for f in usr/lib/zunoos/settings/manifest usr/share/zuno/sample-bundle/manifest;do sed -i "s/^sha256=.*/sha256=$hash/" "$r/$f";done
mkdir -p "$r/usr/share/zunoos/wallpapers" "$r/etc/systemd/system/zuno-session-bus.service.d" "$r/etc/systemd/system/zuno-session.service.d"
install -m644 assets/wallpapers/library-v1/*.jpg "$r/usr/share/zunoos/wallpapers/"
install -m644 config/appearance/bus.conf "$r/etc/systemd/system/zuno-session-bus.service.d/zz-m151-appearance.conf"
install -m644 config/appearance/session.conf "$r/etc/systemd/system/zuno-session.service.d/zz-m151-appearance.conf"
install -m644 config/appearance/dark "$r/usr/share/zunoos/appearance-default"
chroot "$r" systemd-analyze verify zuno-session.service zuno-session-bus.service > "$E/$a-unit-verify.log" 2>&1
mksquashfs "$r" "$D/root-v1.squashfs" -comp gzip -Xcompression-level 1 -b 131072 -processors 2 -noappend -no-progress > "$E/$a-root-build.log" 2>&1
sha256sum "$D/root-v1.squashfs" > "$E/$a-root.sha256"
chmod 444 "$D/root-v1.squashfs"
printf '0\n' > "$E/$a-root-ready.exit"
echo WALLPAPER_ROOT_READY "$a"
