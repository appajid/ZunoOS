#!/bin/sh
# Build zuno-bootcheck. CXX, OPENSSL_CFLAGS and OPENSSL_LIBS select the target SDK.
set -eu
arch=${1:?arm64 or amd64}; out=${2:?output file}; shift 2
case "$arch" in arm64|amd64);;*)exit 64;;esac
# libstdc++ is not in the initramfs. Only libc and libcrypto may be needed.
${CXX:-c++} -std=c++20 -Os -Wall -Wextra -Werror -fno-exceptions -fno-rtti -fstack-protector-strong \
  -D_FORTIFY_SOURCE=2 -fPIE -pie -DTARGET_ARCH="\"$arch\"" "$@" ${OPENSSL_CFLAGS:-} \
  -Wl,-z,max-page-size=4096,-z,separate-code,-z,relro,-z,now,-z,noexecstack -Wl,--as-needed \
  -static-libgcc -static-libstdc++ "$(dirname "$0")/main.cpp" -o "$out" ${OPENSSL_LIBS:--lcrypto}
needed=$(readelf -d "$out" | sed -n 's/.*(NEEDED).*\[\(.*\)\]/\1/p' | sort | tr '\n' ' ')
case "$needed" in "libc.so.6 libcrypto.so.3 "|"ld-linux-aarch64.so.1 libc.so.6 libcrypto.so.3 ");;*)echo "unexpected libraries: $needed" >&2;exit 1;;esac
