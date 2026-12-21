#!/bin/bash
set -euo pipefail
D=build/m13-r8-amd64
cmp tests/m13/agent-gpu.sh "$D/tools/agent.sh"
cmp build/m13-gpu-r2-amd64/virtio-gpu.ko "$D/tools/virtio-gpu.ko"
cmp build/m13-gpu-r2-amd64/virtgpu-build-id "$D/tools/virtgpu-build-id"
cmp /var/tmp/m13-r8-ir-amd64/main/scripts/init-bottom/01-zuno-m13 tests/m13/initramfs-bottom-ram
sha256sum "$D/tools/"* "$D/m13-initrd.img" > "$D/fixture-SHA256SUMS"
echo M13_PREPARED_AMD64_RAM_TOOLS
