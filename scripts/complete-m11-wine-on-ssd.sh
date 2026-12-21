#!/bin/sh
set -eu
sdk=/var/tmp/zuno-compiler.m4-arm64
# Active compiler-only working copy. Authoritative inputs and final artifacts stay on HD2.
[ ! -e "$sdk/src-wine-m11" ]
cp -a "$sdk/mnt/m11-wine/wine-10.0~repack" "$sdk/src-wine-m11"
mkdir "$sdk/build-wine-m11"
chroot "$sdk" sh -c 'cd /build-wine-m11 && /src-wine-m11/configure --enable-win64 --enable-archs=aarch64 --disable-tests --without-x --without-wayland aarch64_CC=clang-19 CC=gcc CFLAGS="-O2 -g -mbranch-protection=standard -Wno-error" CROSSCFLAGS="-O2 -g -mbranch-protection=standard" && make -j2 dlls/ntdll/aarch64-windows/ntdll.dll dlls/ntdll/ntdll.so'
