"""Clone the A3.2 test disk and isolate the actual A/B and rescue trials."""
import json
import os
import shutil
import struct
import subprocess
import sys
from pathlib import Path


arch = sys.argv[1]
assert arch in ('amd64', 'arm64')
os.umask(0o077)
source = Path('build/a32-integrated-r1') / arch
base = Path('build/a33-convergence-r1') / arch
layout = json.loads(Path(f'evidence/c2-r1/{arch}-corrected-template.json').read_text())


def clone(src, dest, mode=0o600):
    assert not dest.exists()
    subprocess.run(['cp', '-c', str(src), str(dest)], check=True)
    dest.chmod(mode)


disk = base / 'slots-test.img'
clone(source / 'installed-test.img', disk)
root = base / 'overlap.squashfs'
with disk.open('r+b') as image:
    image.seek(512)
    header = image.read(512)
    assert header[:8] == b'EFI PART'
    entries, count, width = struct.unpack_from('<QII', header, 72)
    assert count >= 6 and width == 128
    image.seek(entries * 512)
    table = image.read(count * width)
    for index, name in enumerate(('ordinary-a', 'ordinary-b'), 3):
        start, end = struct.unpack_from('<QQ', table, index * width + 32)
        pinned = layout['slots'][name]
        assert start * 512 == pinned['offset'] and (end - start + 1) * 512 == pinned['slot_bytes']
        assert root.stat().st_size < pinned['slot_bytes']
        image.seek(start * 512)
        with root.open('rb') as payload:
            shutil.copyfileobj(payload, image, 4 * 1024**2)
        remaining = pinned['root_bytes'] - root.stat().st_size
        while remaining > 0:
            size = min(remaining, 4 * 1024**2)
            image.write(bytes(size))
            remaining -= size
    image.flush()
    os.fsync(image.fileno())
for phase in ('overlap', 'retired'):
    clone(source / 'rescue.img', base / f'rescue-{phase}.img')
print('A33_DISPOSABLE_IMAGES_READY', arch, flush=True)
