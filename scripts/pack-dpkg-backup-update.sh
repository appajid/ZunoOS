#!/bin/bash
# Construct the verity bundle. Only the update manifest leaves for offline signing.
set -euo pipefail
arch=$1
version=$2
cd /run/dpkg-test
mkdir bundle-input
# RAUC hard-links its input into a staging directory on this same filesystem.
cp /out/preview.squashfs bundle-input/rootfs.squashfs
cat >bundle-input/manifest.raucm <<MANIFEST
[update]
compatible=zunoos-managed-alpha-$arch-update
version=$version
[bundle]
format=verity
[image.rootfs]
filename=rootfs.squashfs
MANIFEST
openssl req -new -newkey rsa:3072 -nodes -x509 -days 1 -subj '/CN=Disposable construction envelope' -keyout key -out cert 2>/dev/null
rauc bundle --cert=cert --key=key bundle-input /out/construction.raucb
python3 - <<'PY'
from pathlib import Path
import os
with open('/out/construction.raucb','rb') as bundle:
    end = bundle.seek(-8,os.SEEK_END)
    size = int.from_bytes(bundle.read(8),'big')
    if not 0 < size <= 65536 or (end-size)%4096:
        raise ValueError('Invalid CMS footer')
    bundle.seek(end-size)
    Path('envelope.cms').write_bytes(bundle.read(size))
PY
openssl cms -verify -binary -inform DER -in envelope.cms -CAfile cert -purpose any -out /out/update-manifest.raucm
grep -Fx "version=$version" /out/update-manifest.raucm
grep -Fx "sha256=$(sha256sum /out/preview.squashfs | cut -d' ' -f1)" /out/update-manifest.raucm
