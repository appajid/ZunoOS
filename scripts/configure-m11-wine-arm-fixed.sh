#!/bin/sh
set -eu
sdk=/var/tmp/zuno-compiler.m4-arm64
chroot "$sdk" sh -c 'cd /mnt/m11-wine/wine-10.0~repack && autoreconf -fi && ./tools/make_requests && ./tools/make_specfiles'
ws='/Volumes/Macintosh HD2/ZunoOS/work/m11-wine-source';mkdir "$ws/build-arm-fix"
chroot "$sdk" sh -c 'cd /mnt/m11-wine/build-arm-fix && ../wine-10.0~repack/configure --enable-win64 --enable-archs=aarch64 --disable-tests --without-x --without-wayland aarch64_CC=clang-19 CC=gcc CFLAGS="-O2 -g -Wno-error"'
printf 'M11_WINE_ARM_CONFIGURED\n'
