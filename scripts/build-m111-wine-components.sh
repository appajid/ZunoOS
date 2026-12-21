#!/bin/sh
set -eu
sdk=/var/tmp/zuno-compiler.m4-arm64
chroot "$sdk" sh -c 'cd /mnt/m11-wine/wine-10.0~repack && sed -n "119,139p" debian/rules | sh'
chroot "$sdk" sh -c 'cd /mnt/m11-wine/build-arm-pac-enabled && ./config.status && make -j2 dlls/ntdll/aarch64-windows/ntdll.dll dlls/ntdll/ntdll.so'
