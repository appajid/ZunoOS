#!/bin/bash
set -euo pipefail
sdk=/var/tmp/zuno-compiler.m4-arm64
for a in arm64 amd64;do
 out=build/m13-gpu-r2-$a;mkdir "$out"
 src=$sdk/src-m13-virtgpu-r2-$a;[ ! -e "$src" ];cp -a "$sdk/zuno-kernel734/drivers/gpu/drm/virtio" "$src"
 python3 - "$src/virtgpu_kms.c" <<'PY'
from pathlib import Path
import sys
p=Path(sys.argv[1]);s=p.read_text();assert s.count('case PM_HIBERNATION_PREPARE:')==1;s=s.replace('case PM_HIBERNATION_PREPARE:','case PM_SUSPEND_PREPARE:\n\tcase PM_HIBERNATION_PREPARE:').replace('S4 not allowed when VIRGL is enabled','S3/S4 not allowed when VIRGL is enabled').replace('case PM_POST_HIBERNATION:','case PM_POST_SUSPEND:\n\tcase PM_POST_HIBERNATION:');p.write_text(s)
PY
 diff -u --label a/drivers/gpu/drm/virtio/virtgpu_kms.c --label b/drivers/gpu/drm/virtio/virtgpu_kms.c "$sdk/zuno-kernel734/drivers/gpu/drm/virtio/virtgpu_kms.c" "$src/virtgpu_kms.c" > "$out/virtgpu-s3.patch" || [ "$?" = 1 ]
 cp "$src/virtgpu_kms.c" "$out/virtgpu_kms.c"
 arch=arm64;[ "$a" != amd64 ]||arch=x86
 chroot "$sdk" make -C /zuno-kernel734 O=/kernel734-out-$a ARCH=$arch LLVM=-19 M=/src-m13-virtgpu-r2-$a -j2 modules
 key=$sdk/kernel734-out-$a/certs/signing_key.pem
 cert=$sdk/kernel734-out-$a/certs/signing_key.x509
 chroot "$sdk" llvm-strip-19 --strip-debug /src-m13-virtgpu-r2-$a/virtio-gpu.ko
 chroot "$sdk" /kernel734-out-$a/scripts/sign-file sha256 /kernel734-out-$a/certs/signing_key.pem /kernel734-out-$a/certs/signing_key.x509 /src-m13-virtgpu-r2-$a/virtio-gpu.ko
 cp "$src/virtio-gpu.ko" "$out/virtio-gpu.ko"
 chroot "$sdk" readelf -h /src-m13-virtgpu-r2-$a/virtio-gpu.ko > "$out/ELF.txt"
 sha256sum "$out/"* > "$out/SHA256SUMS"
 echo M13_VIRTGPU_BUILT "$a"
done
