#!/bin/sh
set -eu
sdk=/var/tmp/zuno-compiler.m4-arm64
ws='/Volumes/Macintosh HD2/ZunoOS/work/m11-wine-source'
cp cache/m11/wine-arm-fix/pac.patch cache/m11/wine-arm-fix/bti.patch "$ws/"
chroot "$sdk" apt-get install -y --no-install-recommends --no-upgrade autoconf
chroot "$sdk" sh -c 'cd /mnt/m11-wine/wine-10.0~repack && patch -p1 --fuzz=0 --dry-run -i ../pac.patch && patch -p1 --fuzz=0 -i ../pac.patch && patch -p1 --fuzz=0 --dry-run -i ../bti.patch && patch -p1 --fuzz=0 -i ../bti.patch'
chroot "$sdk" sh -c 'cd /mnt/m11-wine/wine-10.0~repack && autoreconf -f && ./tools/make_requests && ./tools/make_specfiles'
mkdir "$ws/build-arm-fix"
chroot "$sdk" sh -c 'cd /mnt/m11-wine/build-arm-fix && ../wine-10.0~repack/configure --enable-win64 --enable-archs=aarch64 --disable-tests --without-x --without-wayland aarch64_CC=clang-19 CC=gcc CFLAGS="-O2 -g -Wno-error"'
printf 'M11_WINE_ARM_CONFIGURED\n'
