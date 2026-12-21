"""Check signed Managed Alpha guest evidence and publish it to Macintosh HD2."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import hashlib
import json
import os
import struct
import tempfile
import zlib

ARCHES = ('amd64', 'arm64')
ROLES = ('update', 'rescue')
ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / 'build/a33-managed-alpha-r1'
EVIDENCE = ROOT / 'evidence/a3.3-managed-alpha-r1'
HD2 = Path('/Volumes/Macintosh HD2/ZunoOS')
RELEASE = HD2 / 'releases/A3.3-managed-alpha-signed-r1'


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def sha(content):
    return hashlib.sha256(content).hexdigest()


def slot_digests(disk, root_size):
    with disk.open('rb') as stream:
        def table(lba):
            stream.seek(lba * 512)
            header = stream.read(512)
            assert header[:8] == b'EFI PART'
            start, count, width, checksum = struct.unpack_from('<QIII', header, 72)
            assert (count, width) == (128, 128)
            stream.seek(start * 512)
            entries = stream.read(count * width)
            assert zlib.crc32(entries) == checksum
            return entries
        primary = table(1)
        assert primary == table(disk.stat().st_size // 512 - 1)
        result = {}
        for slot, index in (('A', 3), ('B', 4)):
            partition = primary[index * 128:(index + 1) * 128]
            assert partition[56:].decode('utf-16le').rstrip('\0') == 'ZUNO_ROOT_' + slot
            start, end = struct.unpack_from('<QQ', partition, 32)
            assert root_size < (end - start + 1) * 512
            stream.seek(start * 512)
            remaining, hasher = root_size, hashlib.sha256()
            while remaining:
                block = stream.read(min(4 * 1024 * 1024, remaining))
                assert block
                hasher.update(block)
                remaining -= len(block)
            result[slot] = hasher.hexdigest()
        return result


def cms_trailer(bundle):
    with bundle.open('rb') as stream:
        stream.seek(-8, 2)
        size = int.from_bytes(stream.read(8), 'big')
        assert 0 < size <= 65536
        stream.seek(-size - 8, 2)
        return stream.read(size)


def add_log(files, result):
    content = (EVIDENCE / result['log']).read_bytes()
    assert sha(content) == result['sha256'] and b'reboot: Power down' in content
    assert b'ALPHA_PIN_SET_OK' in content
    files[result['log']] = content
    return content


def architecture_result(arch, files):
    build = WORK / arch
    root = build / 'managed-alpha.squashfs'
    update = build / 'fixtures/managed-alpha.raucb'
    rescue_image = build / 'managed-rescue.img'
    manifest = (build / 'update-manifest.raucm').read_bytes()
    rescue_pin = (build / 'rescue-template-pin.txt').read_bytes()
    files[f'{arch}-update-manifest.raucm'] = manifest
    files[f'{arch}-rescue-template-pin.txt'] = rescue_pin
    root_sha = manifest.split(b'[image.rootfs]\nsha256=', 1)[1].splitlines()[0].decode()
    assert slot_digests(build / 'qa-slots.img', root.stat().st_size) == dict.fromkeys(('A', 'B'), root_sha)
    for role, assembled in (('update', cms_trailer(update)),
                             ('rescue', (build / 'rescue-template-pin.cms').read_bytes())):
        name = f'{arch}-{role}.cms'
        assert assembled == (HD2 / 'managed-alpha-public-signatures' / name).read_bytes()
        files[f'public-signatures/{name}'] = assembled

    slots = json.loads((EVIDENCE / f'{arch}-slots-signed.json').read_bytes())
    assert [(result['slot'], result['mode']) for result in slots] == [
        ('A', 'signed'), ('B', 'signed'), ('A', 'post-install'),
    ]
    for result in slots:
        content = add_log(files, result)
        assert f"ZUNO_M9 HEALTHY slot={result['slot']}".encode() in content
        assert b'ALPHA_SLOT_CONTEXT_OK' in content and b'HEALTH_FAILED' not in content
        if result['mode'] == 'signed':
            assert f'ZUNO_TRUST VERIFIED manifest_sha256={sha(manifest)} payload_verity=1'.encode() in content
            assert b'INSTALL_WORKER_COMPLETE verified_exit=0' in content and b'ALPHA_STAGE_EXIT=0' in content
    state = (build / 'signed-stopped-grubenv.txt').read_bytes()
    assert set(state.decode().splitlines()) == {'STATE_SCHEMA=1', 'ORDER=A B', 'A_OK=1', 'A_TRY=0', 'B_OK=1', 'B_TRY=0'}
    files[f'{arch}-signed-stopped-grubenv.txt'] = state
    rescue = json.loads((EVIDENCE / f'{arch}-rescue-signed.json').read_bytes())
    content = add_log(files, rescue)
    for marker in (
        b'ALPHA_RESCUE_WRONG_PIN_REFUSED', f'RESCUE_PIN_VERIFIED arch={arch} sha256={sha(rescue_pin)}'.encode(),
        b'M12_INSTALL_PHASE copy_verified', b'M12_INSTALL_PHASE encryption_and_recovery_created',
        f'M12_INSTALL_COMPLETE arch={arch}'.encode(), b'ALPHA_PROVISION_EXIT=0',
        b'ALPHA_RESCUE_ENCRYPTED_IMAGE_AND_BOTH_SLOTS_OK',
    ):
        assert marker in content, marker
    assert content.index(b'RESCUE_PIN_VERIFIED') < content.index(b'Disk unlock: ')
    return {
        'managed_root_sha256': root_sha,
        'managed_root_bytes': root.stat().st_size,
        'signed_bundle_sha256': digest(update),
        'signed_rescue_sha256': digest(rescue_image),
        'slot_boots': slots,
        'slot_installations': ['A to B', 'B to A'],
        'both_slot_payloads_match': True,
        'both_GPT_tables_match': True,
        'rescue': rescue,
        'rescue_provisioned_encrypted_virtual_image': True,
    }


def main():
    assert RELEASE.parent.stat().st_dev != ROOT.stat().st_dev
    files = {}
    for path in (
        ROOT / 'docs/A3.3-Managed-Alpha-Signed-Results.txt',
        ROOT / 'scripts/assemble-managed-alpha.py',
        ROOT / 'scripts/seal-managed-alpha-rescue.sh',
        ROOT / 'scripts/run-managed-alpha-qemu.py',
        ROOT / 'scripts/run-managed-alpha-builder.py',
        ROOT / 'scripts/audit-managed-alpha-signed.sh',
        Path(__file__),
        EVIDENCE / 'signed-assembly.log',
        EVIDENCE / 'rescue-sealing.serial.log',
        EVIDENCE / 'rescue-work.serial.log',
        EVIDENCE / 'amd64-audit.serial.log',
        EVIDENCE / 'arm64-audit.serial.log',
        WORK / 'enrollment-record.json',
    ):
        files[path.name] = path.read_bytes()
    # Per-architecture audit files are accumulated separately before publication.
    def collect(arch):
        architecture_files = {}
        result = architecture_result(arch, architecture_files)
        return arch, result, architecture_files
    architectures = {}
    with ThreadPoolExecutor(max_workers=2) as pool:
        for arch, result, artifacts in pool.map(collect, ARCHES):
            architectures[arch] = result
            files.update(artifacts)
    files['verification.json'] = (json.dumps({
        'status': 'production signed managed Alpha A/B and rescue QEMU verification passed',
        'physical_arm64': 'pending',
        'architectures': architectures,
    }, indent=2) + '\n').encode()
    files['SHA256SUMS'] = ''.join(f'{sha(data)}  {name}\n' for name, data in sorted(files.items())).encode()
    assert not RELEASE.exists()
    with tempfile.TemporaryDirectory(prefix='.managed-alpha-signed-', dir=RELEASE.parent) as temporary:
        stage = Path(temporary) / RELEASE.name
        stage.mkdir()
        for name, data in files.items():
            target = stage / name
            target.parent.mkdir(parents=True, exist_ok=True)
            with target.open('xb') as output:
                output.write(data)
                output.flush()
                os.fsync(output.fileno())
        stage.rename(RELEASE)
    assert {str(path.relative_to(RELEASE)) for path in RELEASE.rglob('*') if path.is_file()} == files.keys()
    assert all((RELEASE / name).read_bytes() == data for name, data in files.items())
    print(f'Read-back verified {len(files)} files on Macintosh HD2.')


if __name__ == '__main__':
    main()
