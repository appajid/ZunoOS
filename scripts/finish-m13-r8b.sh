#!/bin/bash
set -euo pipefail
D=build/m13-r8-amd64
cmp tests/m13/agent-gpu.sh "$D/tools/agent.sh"
cmp build/m13-gpu-r2-amd64/virtio-gpu.ko "$D/tools/virtio-gpu.ko"
cmp build/m13-gpu-r2-amd64/virtgpu-build-id "$D/tools/virtgpu-build-id"
python3 - <<'CHECK'
from pathlib import Path
p=list(Path('/var/tmp/m13-r8-ir-amd64').rglob('scripts/init-bottom/01-zuno-m13'));assert len(p)==1;assert p[0].read_bytes()==Path('tests/m13/initramfs-bottom-ram').read_bytes()
CHECK
sha256sum "$D/tools/"* "$D/m13-initrd.img" > "$D/fixture-SHA256SUMS"
echo M13_PREPARED_AMD64_RAM_TOOLS
