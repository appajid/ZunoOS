#!/bin/bash
# Disposable ARM64 compiler only, with the Debian x86-64 SDK mounted at /x64
# and the private source/build share at /f2. No network needed.
set -euo pipefail
cd /f2
sha256sum -c <<'SUMS'
473ba1ffd6f51ed3025d1d041edc94296e7bfbc6a82baafd660c841fbd7a5453  wine_10.0~repack-6.dsc
e87ff2971c9b2e79fc63341f044d7513e66f3c3782b49609746428caa87c6ee6  wine_10.0~repack.orig.tar.xz
2a8343e7da627528a348e591fcf4531a9935512d771f896226b5f375d4898679  wine_10.0~repack-6.debian.tar.xz
SUMS
mkdir /build-f2
cd /build-f2
dpkg-source --no-check -x /f2/wine_10.0~repack-6.dsc src
cd src
autoreconf -fi
./tools/make_requests
./tools/make_specfiles
cd ..
mkdir b
cd b
# The repacked source lacks generated graphics headers. Only the configuration
# header is used for this server-only build. Reject any other configure error.
if ! ../src/configure --enable-win64 --enable-archs=aarch64 --disable-tests --without-x --without-wayland aarch64_CC=clang-19 CC=gcc CFLAGS="-O2 -Wno-error" >../config.log 2>&1; then
    grep -F 'makedep: error: open wine/vulkan.h : No such file or directory' ../config.log
fi
test -s include/config.h
bash /f2/build-server.sh
