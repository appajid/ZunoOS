#!/bin/bash
set -euo pipefail
arch=$1
case "$arch" in amd64|arm64) ;; *) exit 2;; esac
stage=/alpha
if [[ ${2:-} == r2 ]]; then stage=/alpha/revision-2; fi
base=$stage/$arch
bundle=$base/construction.raucb
manifest=$base/update-manifest.raucm
if [[ ${2:-} != before-signing ]]; then
    cmp "$manifest" "$stage/Offline-Signing/$arch-update-manifest.raucm"
fi
field() { sed -n "s/^$1=//p" "$manifest"; }
signed_tail=$(python3 - "$bundle" <<'PY'
import sys
with open(sys.argv[1],'rb') as f:
    f.seek(-8,2)
    n=int.from_bytes(f.read(8),'big')
    assert 0<n<=65536
    print(n+8)
PY
)
offset=$(( $(stat -c %s "$bundle") - signed_tail - $(field verity-size) ))
test "$offset" -gt 0 && test $(( offset%4096 )) -eq 0
veritysetup verify --no-superblock --hash-offset "$offset" --data-blocks "$((offset/4096))" \
    --data-block-size 4096 --hash-block-size 4096 --hash sha256 --salt "$(field verity-salt)" \
    "$bundle" "$bundle" "$(field verity-hash)"
actual=$(unsquashfs -processors 1 -cat "$bundle" rootfs.squashfs | sha256sum | cut -d' ' -f1)
test "$actual" = "$(field sha256)"
echo "NOTEPAD_PAYLOAD_VERITY_AND_PACKED_ROOT_VERIFIED $arch $actual"
