#!/bin/bash
set -euo pipefail
sdk=/var/tmp/zuno-compiler.m4-arm64
mountpoint -q "$sdk/proc" || mount -t proc proc "$sdk/proc"
a=amd64
chroot "$sdk" make -C /zuno-kernel734 O=/kernel734-out-$a ARCH=x86 LLVM=-19 M=/src-m13-virtgpu-r2-$a -j2 modules
chroot "$sdk" llvm-strip-19 --strip-debug /src-m13-virtgpu-r2-$a/virtio-gpu.ko
chroot "$sdk" /kernel734-out-$a/scripts/sign-file sha256 /kernel734-out-$a/certs/signing_key.pem /kernel734-out-$a/certs/signing_key.x509 /src-m13-virtgpu-r2-$a/virtio-gpu.ko
cp "$sdk/src-m13-virtgpu-r2-$a/virtio-gpu.ko" build/m13-gpu-r2-$a/virtio-gpu.ko
for a in arm64 amd64;do
 d=build/m13-gpu-r2-$a
 chroot "$sdk" readelf -h /src-m13-virtgpu-r2-$a/virtio-gpu.ko > "$d/ELF.txt"
 chroot "$sdk" llvm-objcopy-19 --dump-section .note.gnu.build-id=/src-m13-virtgpu-r2-$a/virtgpu-build-id /src-m13-virtgpu-r2-$a/virtio-gpu.ko
 cp "$sdk/src-m13-virtgpu-r2-$a/virtgpu-build-id" "$d/virtgpu-build-id"
 modinfo "$d/virtio-gpu.ko" > "$d/modinfo.txt"
 sha256sum "$d/virtio-gpu.ko" "$d/virtgpu-build-id" "$d/virtgpu_kms.c" "$d/virtgpu-s3.patch" > "$d/SHA256SUMS"
 echo M13_SIGNED_VIRTGPU_READY "$a"
done
