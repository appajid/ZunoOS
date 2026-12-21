#!/usr/bin/env python3
"""Export just GPT partition three from a stopped C3 QEMU overlay for audit."""
import json
import os
import struct
import subprocess
import sys
from pathlib import Path


source, overlay, destination = (Path(arg).resolve() for arg in sys.argv[1:])
assert not destination.exists()
info = json.loads(subprocess.check_output(['qemu-img', 'info', '--output=json', str(overlay)]))
assert info['format'] == 'qcow2' and Path(info['full-backing-filename']) == source
with source.open('rb') as disk:
    disk.seek(512)
    header = disk.read(512)
    assert header[:8] == b'EFI PART'
    entries_lba, count, entry_size = struct.unpack_from('<QII', header, 72)
    assert count >= 3 and 128 <= entry_size <= 512
    disk.seek(entries_lba * 512 + 2 * entry_size)
    entry = disk.read(entry_size)
    start, end = struct.unpack_from('<QQ', entry, 32)
    assert entry[56:].decode('utf-16le').rstrip('\0') == 'ZUNOBOOT'
    assert 0 < start <= end < source.stat().st_size // 512 and end - start + 1 == 131072
options = (
    f'driver=raw,offset={start * 512},size={(end - start + 1) * 512},'
    f'file.driver=qcow2,file.file.driver=file,file.file.filename={overlay}'
)
os.umask(0o077)
subprocess.run(['qemu-img', 'convert', '--image-opts', '-O', 'raw', options, str(destination)], check=True)
assert destination.stat().st_size == (end - start + 1) * 512
