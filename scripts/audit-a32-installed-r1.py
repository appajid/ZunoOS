#!/usr/bin/env python3
"""Check the complete installed A/B slots and both GPT copies on the host."""
import hashlib
import json
import struct
import sys
import zlib
from pathlib import Path


arch = sys.argv[1]
assert arch in ('amd64', 'arm64')
evidence = Path('evidence/a3.2-integrated-r1')
layout = json.loads(Path(f'evidence/c2-r1/{arch}-corrected-template.json').read_text())
image = Path(f'build/a32-integrated-r1/{arch}/installed-test.img')
size = image.stat().st_size
assert size == layout['template_bytes']
slots = {}
with image.open('rb') as disk:
    def gpt(sector):
        disk.seek(sector * 512)
        header = disk.read(512)
        assert header[:8] == b'EFI PART'
        assert struct.unpack_from('<I', header, 12)[0] == 92
        checksum = zlib.crc32(header[:16] + b'\0' * 4 + header[20:92])
        assert struct.unpack_from('<I', header, 16)[0] == checksum
        entries_lba, count, entry_size, checksum = struct.unpack_from('<QIII', header, 72)
        assert (count, entry_size) == (128, 128)
        disk.seek(entries_lba * 512)
        entries = disk.read(count * entry_size)
        assert zlib.crc32(entries) == checksum
        return header[56:72], entries

    guid, entries = gpt(1)
    assert gpt(size // 512 - 1) == (guid, entries)
    for index, slot in enumerate(('ordinary-a', 'ordinary-b'), 3):
        first, last = struct.unpack_from('<QQ', entries, index * 128 + 32)
        bounds = layout['slots'][slot]
        start, length = first * 512, (last - first + 1) * 512
        assert (start, length) == (bounds['offset'], bounds['slot_bytes'])
        disk.seek(start)
        digest = hashlib.sha256()
        while length:
            block = disk.read(min(length, 8 * 1024 * 1024))
            assert block
            digest.update(block)
            length -= len(block)
        assert digest.hexdigest() == bounds['full_slot_sha256']
        slots[slot] = digest.hexdigest()
(evidence / f'{arch}-installed-slots.json').write_text(json.dumps({
    'architecture': arch, 'primary_and_backup_gpt_valid': True,
    'complete_slot_sha256': slots,
}, indent=2) + '\n')
print('A32_INTEGRATED_SLOT_AUDIT_PASS', arch)
