"""Bind stopped slot payloads and installed verifier binaries to signed evidence."""
import hashlib
import json
from pathlib import Path
import struct
import sys
import zlib


arch = sys.argv[1]
assert arch in ('amd64', 'arm64')
store = Path('evidence/a3.3-ca-replacement-r1')
base = Path('build/a33-ca-replacement-r1') / arch
disk = base / 'slots-test.img'
root = base / 'new.squashfs'


def hash_bytes(fd, count):
    digest = hashlib.sha256()
    while count:
        block = fd.read(min(count, 8 * 1024**2))
        assert block
        digest.update(block)
        count -= len(block)
    return digest.hexdigest()


def gpt(fd, sector):
    fd.seek(sector * 512)
    header = fd.read(512)
    assert header[:8] == b'EFI PART'
    size, checksum = struct.unpack_from('<II', header, 12)
    assert size == 92 and zlib.crc32(header[:16] + bytes(4) + header[20:size]) == checksum
    lba, count, width, checksum = struct.unpack_from('<QIII', header, 72)
    assert count == width == 128
    fd.seek(lba * 512)
    table = fd.read(count * width)
    assert zlib.crc32(table) == checksum
    return header[56:72], table


def slot_payloads(path, size, expected):
    with path.open('rb') as fd:
        guid, table = gpt(fd, 1)
        assert gpt(fd, path.stat().st_size // 512 - 1) == (guid, table)
        audit = {}
        for index, slot in enumerate(('A', 'B'), 3):
            row = table[index * 128:(index + 1) * 128]
            assert row[56:].decode('utf-16le').rstrip('\0') == f'ZUNO_ROOT_{slot}'
            start, end = struct.unpack_from('<QQ', row, 32)
            assert size < (end - start + 1) * 512
            fd.seek(start * 512)
            digest = hash_bytes(fd, size)
            assert expected == digest
            audit[slot] = digest
        return audit


if len(sys.argv) == 3:
    template = Path(sys.argv[2])
    ordinary = base / 'new-ordinary.squashfs'
    expected = (store / f'{arch}-rescue-ordinary.sha256').read_text().strip()
    audit = slot_payloads(template, ordinary.stat().st_size, expected)
    with template.open('rb') as fd:
        pin = hash_bytes(fd, template.stat().st_size)
    assert pin == (base / 'rescue-new-template.sha256').read_text().strip()
    output = {'architecture': arch, 'template_sha256': pin, 'embedded_root_sha256': expected,
              'root_payloads': audit, 'primary_and_backup_GPT_valid': True}
    (store / f'{arch}-rescue-template-audit.json').write_text(json.dumps(output, indent=2) + '\n')
else:
    signing = json.loads((store / f'{arch}-update-signing.json').read_text())
    with root.open('rb') as fd:
        expected = hash_bytes(fd, root.stat().st_size)
    assert expected == signing['root_sha256']
    audit = slot_payloads(disk, root.stat().st_size, expected)
    binaries = {}
    for filename in ('verify-update', 'verify-rescue'):
        path = base / filename
        assert path.stat().st_size < 128 * 1024
        binaries[filename] = {'bytes': path.stat().st_size, 'sha256': hashlib.sha256(path.read_bytes()).hexdigest()}
    output = {'architecture': arch, 'root_payloads': audit,
              'primary_and_backup_GPT_valid': True, 'verifiers': binaries}
    (store / f'{arch}-stopped-audit.json').write_text(json.dumps(output, indent=2) + '\n')
print('CA_REPLACEMENT_IMAGE_READBACK_PASS', arch, flush=True)
