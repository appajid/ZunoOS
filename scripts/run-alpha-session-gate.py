#!/usr/bin/env python3
"""Check lock and suspend ordering on a disposable overlay of the RC1 installation."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import re
import runpy
import shutil
import struct
import subprocess
import tempfile
import time
import zlib

from test_desktop import chord

ROOT = Path(__file__).resolve().parents[1]
HD2 = Path('/Volumes/Macintosh HD2/ZunoOS')
PACKAGE = HD2 / 'releases/Managed-Alpha-1.3.0-QEMU-RC1'
ARCHES = ('amd64', 'arm64')
INDEX_SHA256 = 'c2c9f99a726ea624666dc2ba85c7b20274604ac1a4b9a2593dfe6a69b1e82c23'
TRACE = re.compile(
    rb'(ZUNO_M110 (?:LOCK_MAPPED|UNLOCKED)|ZUNO_DESKTOP CONTROL_(?:REPLY ok=[01]|REQUEST page=5)|'
    rb'PM: suspend (?:entry[^\r\n]*|exit)|ZUNO_ALPHA_SLEEP_[A-Z_]+|ZUNO_WIFI_RECOVERY RESUME_EVIDENCE_READY)'
)
SLOT_A = 3
TEST_BACKEND = b'ZUNO_ALPHA_SLEEP_TEST_BACKEND_COMPLETE'


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def prepare_image(image, expected, patched, scratch):
    """Write just the verified Root A range in a sparse disposable image."""
    output = scratch / 'candidate.img'
    subprocess.run(['qemu-img', 'convert', '-f', 'raw', '-O', 'raw',
                    str(image), str(output)], check=True)
    output.chmod(0o600)
    if sha(output) != expected:
        raise ValueError(f'{patched.name} installed image differs from RC1 provisioning evidence')
    replace_slot_a(output, patched)
    return output


def replace_slot_a(output, patched):
    patched_root = patched / 'root.squashfs'
    expected_sizes = [int(line.split()[0])
                      for line in (patched / 'root-size.txt').read_text().splitlines()]
    expected_hashes = [line.split()[0] for line in (patched / 'roots.sha256').read_text().splitlines()]
    assert len(expected_sizes) == len(expected_hashes) == 2
    assert patched_root.stat().st_size == expected_sizes[1]
    assert sha(patched_root) == expected_hashes[1]
    assert expected_sizes[1] - expected_sizes[0] <= 256 * 1024
    with output.open('r+b') as disk:
        disk.seek(512)
        header = disk.read(512)
        assert header.startswith(b'EFI PART')
        table_lba, count, width, crc = struct.unpack_from('<QIII', header, 72)
        assert (count, width) == (128, 128)
        disk.seek(table_lba * 512)
        table = disk.read(count * width)
        assert zlib.crc32(table) == crc
        begin, end = struct.unpack_from('<QQ', table, SLOT_A * width + 32)
        assert 0 < begin < end and (end + 1 - begin) * 512 == 1024**3
        before, after = expected_sizes
        assert 0 < max(before, after) < (end + 1 - begin) * 512
        disk.seek(begin * 512)
        source_hash = hashlib.sha256()
        remaining = before
        while remaining:
            block = disk.read(min(remaining, 4 * 1024**2))
            if not block:
                raise ValueError('Unexpected end of RC1 Root A')
            source_hash.update(block)
            remaining -= len(block)
        assert source_hash.hexdigest() == expected_hashes[0]
        disk.seek(begin * 512)
        with patched_root.open('rb') as payload:
            shutil.copyfileobj(payload, disk, 4 * 1024**2)
        if before > after:
            disk.write(bytes(before - after))


class IncompleteWake(RuntimeError):
    """The selected virtual board cannot complete a wake cycle."""


def power_observations(sample, events):
    test_backend_completed = TEST_BACKEND in sample
    kernel_entry = not test_backend_completed and ('SUSPEND' in events or b'PM: suspend entry' in sample)
    resume_hook = b'ZUNO_WIFI_RECOVERY RESUME_EVIDENCE_READY' in sample
    kernel_resume = kernel_entry and (b'PM: suspend exit' in sample or resume_hook)
    return {
        'entered_kernel_suspend': kernel_entry,
        'resumed_from_kernel_suspend': kernel_resume,
        'resume_hook_observed': resume_hook,
        'test_backend_completed': test_backend_completed,
    }


def select_suspend(qmp, action):
    chord(qmp, 'alt', 'f')
    qmp.key('home')
    for _ in range(9):
        qmp.key('down')
    action('ZUNO_DESKTOP PAGE id=5', lambda: qmp.key('ret'))
    qmp.key('home')
    qmp.key('ret')
    for _ in range(3):
        qmp.key('right')


def exercise(arch, output, qmp, log, action, wait, login, capture, *, before_suspend=None):
    action('LOCK_MAPPED', lambda: chord(qmp, 'meta_l', 'l'))
    for key in ('w', 'r', 'o', 'n', 'g', '1', '2', '3'):
        qmp.key(key)
    action('AUTH_DENIED', lambda: qmp.key('ret'))
    qmp.key('esc')
    login()

    machine = qmp.execute('query-current-machine')
    select_suspend(qmp, action)
    if before_suspend is not None:
        before_suspend()
    initial = len(log)
    action('ZUNO_DESKTOP CONTROL_REQUEST page=5', lambda: qmp.key('ret'))
    deadline = time.monotonic() + 30
    woke = False
    while time.monotonic() < deadline:
        status = qmp.execute('query-status')['status']
        sample = bytes(log[initial:])
        if status == 'suspended':
            if not machine['wakeup-suspend-support']:
                break
            qmp.execute('system_wakeup')
            woke = True
            deadline = time.monotonic() + 30
        if (b'PM: suspend exit' in sample or b'ZUNO_WIFI_RECOVERY RESUME_EVIDENCE_READY' in sample
                or b'CONTROL_REPLY ok=0' in sample or b'ZUNO_ALPHA_SLEEP_LOCK_REFUSED' in sample
                or TEST_BACKEND in sample):
            break
        time.sleep(.25)

    sample = bytes(log[initial:])
    events = [event['event'] for event in qmp.events if event['event'] in ('SUSPEND', 'WAKEUP')]
    power = power_observations(sample, events)
    refused = b'CONTROL_REPLY ok=0' in sample
    acknowledged = b'ZUNO_ALPHA_SLEEP_LOCK_CONFIRMED' in sample
    locked_before_entry = None
    if power['entered_kernel_suspend']:
        locked_at = sample.find(b'LOCK_MAPPED')
        before = sample.find(b'PM: suspend entry')
        if before < 0:
            before = sample.find(b'ZUNO_ALPHA_SLEEP_LOCK_CONFIRMED')
        locked_before_entry = 0 <= locked_at < before
    result = {
        'architecture': arch, 'wrong_password_while_locked': 'refused',
        'wake_supported': machine['wakeup-suspend-support'], 'qmp_wakeup': woke,
        'qmp_power_events': events,
        **power,
        'desktop_suspend_refused': refused, 'locked_before_suspend_entry': locked_before_entry,
        'guard_acknowledged': acknowledged,
        'sequence': [match.decode() for match in TRACE.findall(sample)],
    }
    (output / 'suspend-probe.json').write_text(json.dumps(result, indent=2) + '\n')
    if (not power['resumed_from_kernel_suspend'] and not refused
            and not power['test_backend_completed'] and b'ZUNO_ALPHA_SLEEP_LOCK_REFUSED' not in sample):
        if machine['wakeup-suspend-support']:
            raise RuntimeError('Guest did not complete the requested suspend and resume')
        raise IncompleteWake('The QEMU machine cannot wake through QMP')
    if b'LOCK_MAPPED' in sample:
        if acknowledged:
            time.sleep(2)
        capture('after-suspend-locked')
        for key in ('w', 'r', 'o', 'n', 'g', '1', '2', '3'):
            qmp.key(key)
        action('AUTH_DENIED', lambda: qmp.key('ret'))
        qmp.key('esc')
        login()
        result['wrong_password_after_suspend'] = 'refused'
    qmp.key('esc')
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('evidence', type=Path)
    parser.add_argument('--arch', choices=ARCHES, action='append')
    parser.add_argument('--patched-root-dir', type=Path)
    parser.add_argument('--arm-qemu-probe', action='store_true')
    args = parser.parse_args()
    if args.arm_qemu_probe and (not args.patched_root_dir or args.arch not in (None, ['arm64'])):
        parser.error('The ARM QEMU probe needs the patched roots and selects arm64')
    run = runpy.run_path(str(ROOT / 'scripts/run-alpha-session-desktop.py'))['run']
    index_file = PACKAGE / 'release-index.json'
    if sha(index_file) != INDEX_SHA256:
        raise ValueError('Unexpected signed RC1 release index')
    index = json.loads(index_file.read_bytes())
    proof_path = PACKAGE / 'evidence/exact-candidate-qemu.json'
    proof_sha = next(row['sha256'] for row in index['artifacts']
                     if row['path'] == 'evidence/exact-candidate-qemu.json')
    if sha(proof_path) != proof_sha:
        raise ValueError('RC1 installed-image provenance differs from the signed index')
    proof = json.loads(proof_path.read_bytes())

    def check(arch):
        image = HD2 / 'build/managed-alpha-1.3.0-qemu-rc1-tests' / arch / 'fresh-installed.img'
        expected = proof['architectures'][arch]['rescue']['fresh_installed_sha256']
        if not args.patched_root_dir and sha(image) != expected:
            raise ValueError(f'{arch} installed image differs from RC1 provisioning evidence')
        result = {}

        def check_suspend(*args):
            result.update(exercise(arch, output, *args))

        output = args.evidence / arch
        with tempfile.TemporaryDirectory(prefix=f'alpha-session-{arch}-', dir='/private/tmp') as scratch:
            scratch = Path(scratch)
            guest_image = prepare_image(image, expected, args.patched_root_dir / arch, scratch) if args.patched_root_dir else image
            if args.arm_qemu_probe:
                replace_slot_a(guest_image, args.patched_root_dir / 'arm64-qemu-probe')
            try:
                run(arch, guest_image, scratch / 'desktop.qcow2', output, exercise=check_suspend)
            except IncompleteWake:
                result.update(json.loads((output / 'suspend-probe.json').read_text()))
                result['status'] = 'wake unqualified'
                result['runtime_serial_sha256'] = sha(output / 'desktop.serial.log')
                result['tested_image_sha256'] = sha(guest_image)
            else:
                result['status'] = 'completed'
                result['tested_image_sha256'] = json.loads((output / 'runtime.json').read_text())['rescued_input_sha256']
        if args.patched_root_dir:
            result['patched_root_sha256'] = sha(args.patched_root_dir / arch / 'root.squashfs')
            if args.arm_qemu_probe:
                result['test_root_sha256'] = sha(args.patched_root_dir / 'arm64-qemu-probe/root.squashfs')
        elif result['tested_image_sha256'] != expected:
            raise ValueError(f'{arch} backing image changed during the test')
        result['rc1_installed_image_sha256'] = expected
        result['rc1_release_index_sha256'] = INDEX_SHA256
        result['physical_arm64'] = 'pending'
        (output / 'session-gate.json').write_text(json.dumps(result, indent=2) + '\n')
        return result

    targets = ['arm64'] if args.arm_qemu_probe else (args.arch or ARCHES)
    with ThreadPoolExecutor(max_workers=2) as pool:
        for result in pool.map(check, targets):
            print(json.dumps(result), flush=True)


if __name__ == '__main__':
    main()
