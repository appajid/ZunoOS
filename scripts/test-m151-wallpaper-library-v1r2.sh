#!/bin/bash
set -euo pipefail
a=$1;sdk=/var/tmp/zuno-compiler.m4-$a;src=src-m151-wallpaper-library-v1r2;out=out-m151-wallpaper-library-v1r2
[ ! -e "$sdk/$src" ];mkdir "$sdk/$src" "$sdk/$out"
cp -a hardware-native "$sdk/$src/";cp tests/m151/wallpapers.cpp tests/m151/preview.cpp "$sdk/$src/"
mkdir -p "$sdk/usr/share/zunoos/wallpapers" "$sdk/usr/share/zunoos/branding"
install -m444 assets/wallpapers/library-v1/*.jpg "$sdk/usr/share/zunoos/wallpapers/"
unsquashfs -cat build/m1410-r2-$a/root-v1.squashfs usr/share/zunoos/branding/symbol.png > "$sdk/usr/share/zunoos/branding/symbol.png"
chroot "$sdk" sh /$src/hardware-native/build.sh /$src/hardware-native /$out/product
for test in wallpapers preview;do
 chroot "$sdk" sh -c "c++ -std=c++20 -Os -Wall -Wextra -Werror -I/$src/hardware-native /$src/$test.cpp /$src/hardware-native/desktop.cpp /$src/hardware-native/notifications.cpp -o /$out/$test \$(pkg-config --cflags --libs cairo dbus-1 libjpeg)"
 chroot "$sdk" env TZ=Asia/Kolkata /$out/$test /$out
done
mkdir -p evidence/m15.1-wallpaper-library-v1/$a
cp "$sdk/$out/"*.png evidence/m15.1-wallpaper-library-v1/$a/
sha256sum "$sdk/$out/product/zuno-settings" > evidence/m15.1-wallpaper-library-v1/$a/product.sha256
# Runtime dependency already exists in accepted target roots; no package added.
unsquashfs -ll build/m1410-r2-$a/root-v1.squashfs | grep 'libjpeg.so.62' > evidence/m15.1-wallpaper-library-v1/$a/inherited-jpeg-library.txt
printf 'M151_WALLPAPER_NATIVE_PASS %s\n' "$a"
