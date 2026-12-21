#!/bin/bash
set -euo pipefail
sdk=/var/tmp/zuno-compiler.m4-arm64;d=build/m13-lpc-r2-amd64
cp "$d/lpc_ich.ko" "$d/lpc_ich.unsigned-inspection-pilot.ko"
# ELF inspection rewrites the file; append the signature only after inspection.
chroot "$sdk" /kernel734-out-amd64/scripts/sign-file sha256 /kernel734-out-amd64/certs/signing_key.pem /kernel734-out-amd64/certs/signing_key.x509 /src-m13-lpc-r2/lpc_ich.ko
cp "$sdk/src-m13-lpc-r2/lpc_ich.ko" "$d/lpc_ich.ko"
modinfo "$d/lpc_ich.ko" > "$d/modinfo.txt"
sha256sum "$d/lpc_ich.ko" "$d/lpc-build-id" "$d/lpc_ich.c" "$d/lpc-qemu-s3.patch" > "$d/SHA256SUMS"
echo M13_LPC_SIGNED_AFTER_FINAL_INSPECTION
