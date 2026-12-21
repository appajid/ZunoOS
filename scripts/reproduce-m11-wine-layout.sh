#!/bin/sh
# Run inside the prepared ARM64 SDK, with authenticated Debian source archives in $1.
set -eu
inputs=$1;workspace=$2
case "$workspace" in /*);;*)exit 64;;esac
[ ! -e "$workspace" ];mkdir "$workspace"
cp "$inputs"/wine_10.0~repack-6.dsc "$inputs"/wine_10.0~repack-6.debian.tar.xz "$inputs"/wine_10.0~repack.orig.tar.xz "$workspace/"
cd "$workspace"
# Archive SHA-256 must match the recorded authenticated APT source acquisition.
dpkg-source --no-check -x wine_10.0~repack-6.dsc
src=$workspace/wine-10.0~repack
cd "$src"
patch -p1 --fuzz=0 -i "$inputs/pac.patch"
patch -p1 --fuzz=0 -i "$inputs/bti.patch"
autoreconf -fi
./tools/make_unicode;./tools/make_requests;./tools/make_specfiles
(cd dlls/dsound && ./make_fir)
(cd dlls/opengl32 && ./make_opengl)
(cd dlls/winevulkan && ./make_vulkan -x /usr/share/vulkan/registry/vk.xml -X /usr/share/vulkan/registry/video.xml)
sed -n '119,139p' debian/rules | sh
mkdir "$workspace/build";cd "$workspace/build"
"$src/configure" --prefix=/usr --exec-prefix=/usr --libdir=/usr/lib/aarch64-linux-gnu/wine --bindir=/usr/lib/wine --mandir=/usr/share/man --includedir=/usr/include/wine --datarootdir=/usr/share/wine --enable-win64 --enable-archs=aarch64 --disable-tests --without-x --without-wayland aarch64_CC=clang-19 CC=gcc CFLAGS='-O2 -g -mbranch-protection=standard -Wno-error' CROSSCFLAGS='-O2 -g -mbranch-protection=standard'
ln -s "$src/include/wine/server_tmpdir.h" include/wine/server_tmpdir.h
vendor='Debian 10.0~repack-6 + ZunoOS upstream ARM64 fixes'
make dlls/ntdll/unix/version.h VENDOR="$vendor"
ln -s "$workspace/build/dlls/ntdll/unix/version.h" "$src/dlls/ntdll/unix/version.h"
make -j2 dlls/ntdll/aarch64-windows/ntdll.dll dlls/ntdll/ntdll.so VENDOR="$vendor"

make -W dlls/ntdll/unix/signal_arm64.o dlls/ntdll/ntdll.so LDFLAGS="-Wl,-z,max-page-size=4096,-z,separate-code" VENDOR="$vendor"
