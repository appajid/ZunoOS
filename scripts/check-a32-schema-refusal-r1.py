#!/usr/bin/env python3
"""Confirm an integrated installation refuses an unknown boot-state schema."""
import hashlib
import json
import subprocess
import sys
import tempfile
import time
from pathlib import Path


arch, name, evidence = sys.argv[1:]
assert arch in ('amd64', 'arm64')
arm = arch == 'arm64'
image = Path(name).resolve()
assert image.is_file() and image.stat().st_mode & 0o077 == 0
log = Path(evidence) / f'{arch}-unknown-schema.serial.log'
marker = b'ZUNO_M9 UNSUPPORTED_STATE_SCHEMA schema=99 recovery_media_required=1'

with tempfile.TemporaryDirectory(prefix='a32-schema-', dir='/private/tmp') as td:
    cmd = ['qemu-system-aarch64' if arm else 'qemu-system-x86_64',
           '-machine', 'virt' if arm else 'q35', '-accel', 'hvf' if arm else 'tcg',
           '-cpu', 'host' if arm else 'max', '-m', '1024', '-smp', '2',
           '-display', 'none', '-serial', 'stdio', '-monitor', 'none', '-nic', 'none',
           '-drive', f'file={image},format=raw,if=virtio,snapshot=on']
    if arm:
        firmware = Path('/opt/homebrew/share/qemu')
        variables = Path(td) / 'vars.fd'
        subprocess.run(['cp', str(firmware / 'edk2-arm-vars.fd'), str(variables)], check=True)
        cmd += ['-drive', f'if=pflash,unit=0,format=raw,readonly=on,file={firmware}/edk2-aarch64-code.fd',
                '-drive', f'if=pflash,unit=1,format=raw,file={variables}']
    with log.open('xb') as output:
        process = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=output, stderr=output)
        deadline = time.monotonic() + 300
        try:
            while marker not in log.read_bytes():
                if process.poll() is not None or time.monotonic() >= deadline:
                    raise RuntimeError(f'{arch} missing schema refusal marker')
                time.sleep(.1)
            time.sleep(.5)
        finally:
            if process.poll() is None:
                process.terminate()
                process.wait(timeout=10)
    raw = log.read_bytes()
    assert all(item not in raw for item in
               (b'GRUB_SELECT', b'Enter passphrase', b'M12_ENCRYPTED_STATE_UNLOCKED'))
    (Path(evidence) / f'{arch}-unknown-schema.json').write_text(json.dumps({
        'architecture': arch, 'schema': 99, 'before_slot_selection': True,
        'before_passphrase_request': True, 'serial_sha256': hashlib.sha256(raw).hexdigest(),
        'physical_ARM64': 'pending',
    }, indent=2) + '\n')
print('A32_INTEGRATED_UNKNOWN_SCHEMA_REFUSED', arch, flush=True)
