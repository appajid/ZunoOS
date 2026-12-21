"""Replace the embedded template's A/B payloads at verified GPT boundaries."""
import json
import os
from pathlib import Path
import shutil
import struct
import sys
import zlib


template, root, previous = (Path(argument) for argument in sys.argv[1:4])
preceding_span = int(sys.argv[4]) if len(sys.argv) == 5 else 0
layout = json.loads(previous.read_text())
assert template.stat().st_size == layout['template_bytes']
with template.open('r+b') as disk:
    disk.seek(512)
    header = disk.read(512)
    assert header[:8] == b'EFI PART'
    table_lba, count, width, checksum = struct.unpack_from('<QIII', header, 72)
    assert (count, width) == (128, 128)
    disk.seek(table_lba * 512)
    table = disk.read(count * width)
    assert zlib.crc32(table) == checksum
    for index, slot in enumerate(('ordinary-a', 'ordinary-b'), start=3):
        row = table[index * width:(index + 1) * width]
        begin, end = struct.unpack_from('<QQ', row, 32)
        expected = layout['slots'][slot]
        assert begin * 512 == expected['offset'] and (end - begin + 1) * 512 == expected['slot_bytes']
        assert root.stat().st_size < expected['slot_bytes']
        disk.seek(begin * 512)
        with root.open('rb') as payload:
            shutil.copyfileobj(payload, disk, 4 * 1024**2)
        assert 0 <= preceding_span <= expected['slot_bytes']
        remaining = max(expected['root_bytes'], preceding_span) - root.stat().st_size
        while remaining > 0:
            size = min(remaining, 4 * 1024**2)
            disk.write(bytes(size))
            remaining -= size
    disk.flush()
    os.fsync(disk.fileno())
