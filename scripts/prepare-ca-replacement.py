"""Materialize isolated CA replacement fixtures on Macintosh HD2."""
import json
import os
import shutil
import struct
import subprocess
import sys
from pathlib import Path


arch, mode = sys.argv[1:]
assert arch in ('amd64', 'arm64') and mode in ('slots', 'rescue')
os.umask(0o077)
base = Path('build/a33-ca-replacement-r1') / arch


def clone(source, destination):
    assert not destination.exists()
    subprocess.run(['cp', '-c', str(source), str(destination)], check=True)
    destination.chmod(0o600)


if mode == 'rescue':
    source = Path('build/a33-convergence-r1') / arch / 'rescue-retired.img'
    for phase in ('old', 'new'):
        clone(source, base / f'rescue-{phase}.img')
else:
    source = Path('build/a32-integrated-r1') / arch / 'installed-test.img'
    disk = base / 'slots-test.img'
    clone(source, disk)
    root = base / 'old.squashfs'
    layout = json.loads(Path(f'evidence/c2-r1/{arch}-corrected-template.json').read_text())
    with disk.open('r+b') as image:
        image.seek(512)
        header = image.read(512)
        assert header[:8] == b'EFI PART'
        entries, count, width = struct.unpack_from('<QII', header, 72)
        assert count >= 6 and width == 128
        image.seek(entries * 512)
        table = image.read(count * width)
        for index, name in enumerate(('ordinary-a', 'ordinary-b'), 3):
            entry = table[index * width:(index + 1) * width]
            assert entry[56:].decode('utf-16le').rstrip('\0') == 'ZUNO_ROOT_' + name[-1].upper()
            start, end = struct.unpack_from('<QQ', entry, 32)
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
    (base / 'slots-ready').touch(exist_ok=False)
print('CA_REPLACEMENT_FIXTURES_READY', arch, mode, flush=True)
