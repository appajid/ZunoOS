#!/usr/bin/env python3
"""Check both RC2 template slots and their zero-filled unused regions."""
import hashlib
import json
from pathlib import Path
import sys


template, expected, root_bytes, layout = sys.argv[1:]
root_bytes = int(root_bytes)
geometry = json.loads(Path(layout).read_bytes())
result = {}
with Path(template).open('rb') as disk:
    for slot, position in geometry['slots'].items():
        disk.seek(position['offset'])
        payload = hashlib.sha256()
        left = root_bytes
        while left:
            chunk = disk.read(min(4 * 1024**2, left))
            if not chunk:
                raise ValueError(f'Truncated payload in {slot}')
            payload.update(chunk)
            left -= len(chunk)
        if payload.hexdigest() != expected:
            raise ValueError(f'Root hash mismatch in {slot}')
        left = position['slot_bytes'] - root_bytes
        while left:
            chunk = disk.read(min(4 * 1024**2, left))
            if not chunk or chunk.count(0) != len(chunk):
                raise ValueError(f'Truncated or nonzero unused space in {slot}')
            left -= len(chunk)
        result[slot] = {'root_sha256': expected, 'root_bytes': root_bytes, 'unused_tail_zero': True}
print(json.dumps(result, indent=2))
