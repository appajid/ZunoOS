#!/bin/sh
set -eu
d='/Volumes/Macintosh HD2/ZunoOS/work/m12-rauc-source'
[ ! -e "$d" ];mkdir -p "$d"
cp /var/tmp/zuno-compiler.m4-arm64/tmp/rauc_1.13.orig.tar.xz /var/tmp/zuno-compiler.m4-arm64/tmp/rauc_1.13-3+deb13u1.debian.tar.xz /var/tmp/zuno-compiler.m4-arm64/tmp/rauc_1.13-3+deb13u1.dsc "$d/"
sha256sum "$d/"* > evidence/m12/rauc-source-SHA256SUMS
chroot /var/tmp/zuno-compiler.m4-arm64 sh -c 'cc --version | head -n1;clang-19 --version | head -n1;ld.lld-19 --version;rustc --version;cargo --version;meson --version' > evidence/m12-k734r2/toolchain-versions.txt
