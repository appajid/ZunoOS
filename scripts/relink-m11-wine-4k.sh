#!/bin/sh
set -eu
sdk=/var/tmp/zuno-compiler.m4-arm64
chroot "$sdk" sh -c 'cd /build-wine-m11-debian-layout && cp dlls/ntdll/ntdll.so dlls/ntdll/ntdll-before-4k.so && make -W dlls/ntdll/unix/signal_arm64.o dlls/ntdll/ntdll.so LDFLAGS="-Wl,-z,max-page-size=4096,-z,separate-code" VENDOR="Debian 10.0~repack-6 + ZunoOS upstream ARM64 fixes" && readelf -lW dlls/ntdll/ntdll.so'
