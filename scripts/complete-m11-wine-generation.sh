#!/bin/sh
set -eu
sdk=/var/tmp/zuno-compiler.m4-arm64
chroot "$sdk" apt-get build-dep -y --no-install-recommends wine=10.0~repack-6
chroot "$sdk" sh -c 'cd /mnt/m11-wine/wine-10.0~repack && ./tools/make_unicode && ./tools/make_requests && ./tools/make_specfiles && cd dlls/dsound && ./make_fir && cd ../opengl32 && ./make_opengl && cd ../winevulkan && ./make_vulkan -x /usr/share/vulkan/registry/vk.xml -X /usr/share/vulkan/registry/video.xml'
chroot "$sdk" sh -c 'cd /mnt/m11-wine/build-arm-pac-enabled && ../wine-10.0~repack/configure --enable-win64 --enable-archs=aarch64 --disable-tests --without-x --without-wayland aarch64_CC=clang-19 CC=gcc CFLAGS="-O2 -g -mbranch-protection=standard -Wno-error" CROSSCFLAGS="-O2 -g -mbranch-protection=standard"'
printf 'M11_PAC_ENABLED_WINE_GENERATED\n'
