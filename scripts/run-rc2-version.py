#!/usr/bin/env python3
"""Boot the corrected RC2 root and open the ordinary System page."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import runpy
import struct
import subprocess
import tempfile
import zlib

ROOT = Path(__file__).resolve().parents[1]
R2 = ROOT/'build/managed-alpha-rc2-r2'
RC1 = ROOT/'build/managed-alpha-1.3.0-qemu-rc1-tests'
DESKTOP = runpy.run_path(str(ROOT/'scripts/run-alpha-session-desktop.py'))
SIGNED = runpy.run_path(str(ROOT/'scripts/run-rc2-signed.py'))
sha = DESKTOP['sha']


def write_root_slot(source, payload, image, scratch, slot):
    partition = {'A': 3, 'B': 4}[slot]
    with source.open('rb') as disk:
        disk.seek(512)
        header = disk.read(512)
        address, count, width, checksum = struct.unpack_from('<QIII', header, 72)
        if header[:8] != b'EFI PART' or (count, width) != (128, 128):
            raise ValueError('Invalid QA source geometry')
        disk.seek(address * 512)
        table = disk.read(count * width)
        row = table[partition*width:(partition+1)*width]
        if zlib.crc32(table) != checksum or row[56:].decode('utf-16le').rstrip('\0') != f'ZUNO_ROOT_{slot}':
            raise ValueError(f'Invalid Root {slot} entry')
        first, last = struct.unpack_from('<QQ', row, 32)
        if not 0 < payload.stat().st_size < (last-first+1)*512:
            raise ValueError(f'Corrected root exceeds the Root {slot} partition')
    payload_link = scratch/f'root-{slot}.squashfs'
    payload_link.symlink_to(payload.resolve())
    subprocess.run(['qemu-io', '-f', 'qcow2', '-c',
                    f'write -q -s {payload_link.name} {first*512} {payload.stat().st_size}', str(image.resolve())],
                   cwd=scratch, check=True)


def write_slot_a(source, payload, image, scratch):
    write_root_slot(source, payload, image, scratch, 'A')


def check(arch, evidence):
    bundle = R2/arch
    payload = bundle/'managed-alpha.squashfs'
    expected = (bundle/'expected-root.txt').read_text().split()[0]
    if sha(payload) != expected or (bundle/'changed-root-files.txt').read_text() != 'usr/lib/zunoos/system-version\n':
        raise ValueError(f'{arch} corrected RC2 root differs from the verified build')
    source = RC1/arch/'fresh-installed.img'
    def system_page(qmp, log, action, wait, login, capture):
        if b'ZUNO_M9 HEALTHY slot=A version=1.3.1 ' not in log:
            raise ValueError(f'{arch} boot did not report 1.3.1')
        action('ZUNO_M148 SYSTEM_SNAPSHOT valid=1', lambda: qmp.key('f12'))
        capture('system')
        qmp.key('esc')

    output = evidence/arch
    with tempfile.TemporaryDirectory(prefix=f'rc2-version-{arch}-', dir='/private/tmp') as directory:
        scratch = Path(directory)
        image = scratch/'candidate.qcow2'
        SIGNED['overlay'](source, image)
        image.chmod(0o600)
        write_slot_a(source, payload, image, scratch)
        DESKTOP['run'](arch, image, scratch/'desktop.qcow2', output, exercise=system_page, image_format='qcow2')
    serial = output/'desktop.serial.log'
    if b'debug-shell.service' in serial.read_bytes():
        raise ValueError(f'{arch} boot unexpectedly exposed the debug shell')
    (output/'version.json').write_text(json.dumps({
        'architecture': arch, 'runtime_version': '1.3.1', 'root_sha256': expected,
        'serial_sha256': sha(serial), 'system_screenshot_sha256': sha(output/'system.png'),
        'ordinary_boot': True, 'physical_arm64': 'pending',
    }, indent=2) + '\n')
    print(arch, 'RC2_RUNTIME_VERSION_1_3_1_PASS', flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--evidence', type=Path, required=True)
    parser.add_argument('--arch', choices=('amd64', 'arm64'), action='append')
    args = parser.parse_args()
    with ThreadPoolExecutor(max_workers=2) as pool:
        list(pool.map(lambda arch: check(arch, args.evidence), args.arch or ('amd64', 'arm64')))


if __name__ == '__main__':
    main()
