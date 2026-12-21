#!/bin/sh
set -eu
sdk=/var/tmp/zuno-compiler.m4-arm64
ws='/Volumes/Macintosh HD2/ZunoOS/work/m11-wine-source'
[ ! -e "$sdk/wine-m11-archives" ];mkdir "$sdk/wine-m11-archives"
cp "$ws/wine_10.0~repack-6.dsc" "$ws/wine_10.0~repack-6.debian.tar.xz" "$ws/wine_10.0~repack.orig.tar.xz" "$sdk/wine-m11-archives/"
cp cache/m11/wine-arm-fix/*.patch "$sdk/wine-m11-archives/"
chroot "$sdk" sh -c 'cd /wine-m11-archives && dpkg-source --no-check -x wine_10.0~repack-6.dsc && cd wine-10.0~repack && patch -p1 --fuzz=0 -i ../pac.patch && patch -p1 --fuzz=0 -i ../bti.patch && autoreconf -fi && ./tools/make_unicode && ./tools/make_requests && ./tools/make_specfiles && cd dlls/dsound && ./make_fir && cd ../opengl32 && ./make_opengl && cd ../winevulkan && ./make_vulkan -x /usr/share/vulkan/registry/vk.xml -X /usr/share/vulkan/registry/video.xml'
chroot "$sdk" sh -c 'cd /wine-m11-archives/wine-10.0~repack && sed -n "119,139p" debian/rules | sh'
mkdir "$sdk/build-wine-m11-final"
chroot "$sdk" sh -c 'cd /build-wine-m11-final && /wine-m11-archives/wine-10.0~repack/configure --enable-win64 --enable-archs=aarch64 --disable-tests --without-x --without-wayland aarch64_CC=clang-19 CC=gcc CFLAGS="-O2 -g -mbranch-protection=standard -Wno-error" CROSSCFLAGS="-O2 -g -mbranch-protection=standard" && make -j2 dlls/ntdll/aarch64-windows/ntdll.dll dlls/ntdll/ntdll.so'
