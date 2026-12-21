"""Audit the stopped A/B disk and confirm both slots contain the signed root."""
import hashlib
import json
import struct
import subprocess
import sys
import zlib
from pathlib import Path


arch = sys.argv[1]
assert arch in ('amd64', 'arm64')
base = Path('build/a33-convergence-r1') / arch
disk = base / 'slots-test.img'
root = base / 'retired.squashfs'
evidence = Path('evidence/a3.3-convergence-r1')


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def gpt(stream, sector):
    stream.seek(sector * 512)
    header = stream.read(512)
    assert header[:8] == b'EFI PART'
    size, expected = struct.unpack_from('<II', header, 12)
    assert size == 92
    assert zlib.crc32(header[:16] + bytes(4) + header[20:size]) == expected
    first, count, width, expected = struct.unpack_from('<QIII', header, 72)
    assert count == width == 128
    stream.seek(first * 512)
    table = stream.read(count * width)
    assert zlib.crc32(table) == expected
    return header[56:72], table


root_size = root.stat().st_size
root_digest = sha(root)
bundle = base / 'bundles/rotation.raucb'
with bundle.open('rb') as stream:
    stream.seek(-8, 2)
    length = int.from_bytes(stream.read(8), 'big')
    assert 0 < length <= 65536
    stream.seek(-length - 8, 2)
    signature = stream.read(length)
manifest = subprocess.run([
    '/opt/homebrew/opt/openssl@3/bin/openssl', 'cms', '-verify', '-binary', '-inform', 'DER',
    '-CAfile', 'build/a33-convergence-r1/public/update/retired/ca.pem', '-purpose', 'any',
], input=signature, capture_output=True, check=True).stdout
assert f'sha256={root_digest}\n'.encode() in manifest
slots = {}
with disk.open('rb') as stream:
    guid, table = gpt(stream, 1)
    assert gpt(stream, disk.stat().st_size // 512 - 1) == (guid, table)
    for index, slot in enumerate(('A', 'B'), start=3):
        entry = table[index * 128:(index + 1) * 128]
        assert entry[56:].decode('utf-16le').rstrip('\0') == f'ZUNO_ROOT_{slot}'
        start, end = struct.unpack_from('<QQ', entry, 32)
        assert root_size <= (end - start + 1) * 512
        stream.seek(start * 512)
        digest = hashlib.sha256()
        remaining = root_size
        while remaining:
            block = stream.read(min(remaining, 8 * 1024**2))
            assert block
            digest.update(block)
            remaining -= len(block)
        assert digest.hexdigest() == root_digest
        slots[slot] = digest.hexdigest()

verifier = base / 'zuno-rescue-verify'
assert verifier.stat().st_size <= 128 * 1024
(evidence / f'{arch}-stopped-audit.json').write_text(json.dumps({
    'architecture': arch, 'retired_root_bytes': root_size, 'retired_root_sha256': root_digest,
    'signed_manifest_sha256': hashlib.sha256(manifest).hexdigest(),
    'slot_payload_sha256': slots, 'primary_backup_GPT_valid': True,
    'rescue_verifier_bytes': verifier.stat().st_size, 'rescue_verifier_sha256': sha(verifier),
}, indent=2) + '\n')
print('A33_STOPPED_SLOT_READBACK_PASS', arch)
