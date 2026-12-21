#!/bin/sh
set -eu
sdk=/var/tmp/zuno-compiler.m4-arm64
# objtool reads /proc/self/limits; the custom-init SDK needs an explicit mount.
mountpoint -q "$sdk/proc" || mount -t proc proc "$sdk/proc"
chroot "$sdk" sh -c 'command -v bc >/dev/null && command -v zstd >/dev/null && command -v clang-19 >/dev/null && command -v ld.lld-19 >/dev/null'
for pair in arm64:arm64 amd64:x86;do
 label=${pair%:*};arch=${pair#*:};target=Image;[ "$label" != amd64 ]||target=bzImage
 chroot "$sdk" make -C /zuno-kernel734 O=/kernel734-out-$label ARCH="$arch" LLVM=-19 -j2 "$target" modules
 echo "K734_KERNEL_AND_MODULES_BUILT $label"
done
