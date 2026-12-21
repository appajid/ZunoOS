#!/bin/sh
set -eu
sdk=/var/tmp/zuno-compiler.m4-arm64
chroot "$sdk" apt-get install -y --no-install-recommends --no-upgrade llvm-19 unicode-data
ws='/Volumes/Macintosh HD2/ZunoOS/work/m11-wine-source';mkdir "$ws/build-arm-pac-enabled"
chroot "$sdk" sh -c 'cd /mnt/m11-wine/wine-10.0~repack && ./tools/make_unicode'
chroot "$sdk" sh -c 'cd /mnt/m11-wine/build-arm-pac-enabled && ../wine-10.0~repack/configure --enable-win64 --enable-archs=aarch64 --disable-tests --without-x --without-wayland aarch64_CC=clang-19 CC=gcc CFLAGS="-O2 -g -mbranch-protection=standard -Wno-error" CROSSCFLAGS="-O2 -g -mbranch-protection=standard"'
printf 'M11_PAC_ENABLED_WINE_CONFIGURED\n'
