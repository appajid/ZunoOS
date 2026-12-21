#!/bin/sh
set -eu
sdk=/var/tmp/zuno-compiler.m4-arm64
mkdir "$sdk/build-wine-m11-debian-layout"
chroot "$sdk" sh -c 'cd /build-wine-m11-debian-layout && /wine-m11-archives/wine-10.0~repack/configure --prefix=/usr --exec-prefix=/usr --libdir=/usr/lib/aarch64-linux-gnu/wine --bindir=/usr/lib/wine --mandir=/usr/share/man --includedir=/usr/include/wine --datarootdir=/usr/share/wine --enable-win64 --enable-archs=aarch64 --disable-tests --without-x --without-wayland aarch64_CC=clang-19 CC=gcc CFLAGS="-O2 -g -mbranch-protection=standard -Wno-error" CROSSCFLAGS="-O2 -g -mbranch-protection=standard" && ln -s /wine-m11-archives/wine-10.0~repack/include/wine/server_tmpdir.h include/wine/server_tmpdir.h && make -j2 dlls/ntdll/aarch64-windows/ntdll.dll dlls/ntdll/ntdll.so VENDOR="Debian 10.0~repack-6 + ZunoOS upstream ARM64 fixes"'
