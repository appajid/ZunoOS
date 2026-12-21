#!/bin/sh
set -eu
sdk=/var/tmp/zuno-compiler.m4-arm64
# Active compiler-only working copy. Authoritative inputs and final artifacts stay on HD2.
[ ! -e "$sdk/wine-m11-ssd-source" ]
mkdir "$sdk/wine-m11-ssd-source"
tar -xzf cache/m11/wine-arm-fix/patched-generated-source.tar.gz -C "$sdk/wine-m11-ssd-source"
mkdir "$sdk/build-wine-m11-r2"
chroot "$sdk" sh -c 'cd /build-wine-m11-r2 && /wine-m11-ssd-source/wine-10.0~repack/configure --enable-win64 --enable-archs=aarch64 --disable-tests --without-x --without-wayland aarch64_CC=clang-19 CC=gcc CFLAGS="-O2 -g -mbranch-protection=standard -Wno-error" CROSSCFLAGS="-O2 -g -mbranch-protection=standard" && make -j2 dlls/ntdll/aarch64-windows/ntdll.dll dlls/ntdll/ntdll.so'
