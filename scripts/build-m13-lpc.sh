#!/bin/bash
set -euo pipefail
sdk=/var/tmp/zuno-compiler.m4-arm64;src=$sdk/src-m13-lpc;d=build/m13-lpc-amd64
[ ! -e "$src" ];mkdir "$src" "$d"
cp "$sdk/zuno-kernel734/drivers/mfd/lpc_ich.c" "$src/"
printf 'obj-m := lpc_ich.o\n' > "$src/Makefile"
mountpoint -q "$sdk/proc"||mount -t proc proc "$sdk/proc"
chroot "$sdk" make -C /zuno-kernel734 O=/kernel734-out-amd64 ARCH=x86 LLVM=-19 M=/src-m13-lpc -j2 modules
chroot "$sdk" llvm-strip-19 --strip-debug /src-m13-lpc/lpc_ich.ko
chroot "$sdk" /kernel734-out-amd64/scripts/sign-file sha256 /kernel734-out-amd64/certs/signing_key.pem /kernel734-out-amd64/certs/signing_key.x509 /src-m13-lpc/lpc_ich.ko
chroot "$sdk" llvm-objcopy-19 --dump-section .note.gnu.build-id=/src-m13-lpc/lpc-build-id /src-m13-lpc/lpc_ich.ko
cp "$src/lpc_ich.ko" "$src/lpc-build-id" "$src/lpc_ich.c" "$src/Makefile" "$d/"
modinfo "$d/lpc_ich.ko" > "$d/modinfo.txt"
sha256sum "$d/"* > "$d/SHA256SUMS"
echo M13_LPC_MODULE_BUILT
