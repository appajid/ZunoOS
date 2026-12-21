"""Run real A/B updater rotation and separately boot both rescue policies."""
import hashlib
import json
import os
import pty
import re
import subprocess
import sys
import tempfile
import time
import tty
from pathlib import Path


arch, mode = sys.argv[1:]
assert arch in ('amd64', 'arm64') and mode in ('slots', 'rescue', 'rescue-gate')
arm = arch == 'arm64'
base = (Path('build/a33-convergence-r1') / arch).resolve()
evidence = Path('evidence/a3.3-convergence-r1')
keys = json.loads(Path('config/c2-credentials.local.json').read_text())[arch]


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def start(image, log, temporary, extras=(), readonly=False):
    cmd = [
        'qemu-system-aarch64' if arm else 'qemu-system-x86_64',
        '-machine', 'virt' if arm else 'q35', '-accel', 'hvf' if arm else 'tcg',
        '-cpu', 'host' if arm else 'max', '-m', '1024', '-smp', '2',
        '-display', 'none', '-vga', 'none', '-monitor', 'none', '-serial', 'stdio', '-nic', 'none',
        '-drive', f'file={image},format=raw,if=virtio' + (',readonly=on' if readonly else ''),
        '-object', 'rng-random,id=rng,filename=/dev/urandom', '-device', 'virtio-rng-pci,rng=rng',
    ]
    if arm:
        firmware = Path('/opt/homebrew/share/qemu')
        variables = Path(temporary) / 'vars.fd'
        subprocess.run(['cp', str(firmware / 'edk2-arm-vars.fd'), str(variables)], check=True)
        cmd += ['-drive', f'if=pflash,unit=0,format=raw,readonly=on,file={firmware}/edk2-aarch64-code.fd',
                '-drive', f'if=pflash,unit=1,format=raw,file={variables}']
    with log.open('xb') as output:
        return subprocess.Popen(cmd + list(extras), stdin=subprocess.PIPE, stdout=output, stderr=output)


def serial_send(process, text):
    process.stdin.write(text.encode() + b'\n')
    process.stdin.flush()


def stop(process):
    if process.poll() is None:
        process.terminate()
        try:
            process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=10)


def wait(process, log, marker, sent=None, count=1, timeout=900):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        raw = log.read_bytes()
        if sent is not None:
            requests = raw.count(b'Enter passphrase for ')
            if requests > sent[0]:
                assert requests == sent[0] + 1
                serial_send(process, keys['disk'])
                sent[0] += 1
        if raw.count(marker.encode()) >= count:
            print(arch, marker, flush=True)
            return raw
        if process.poll() is not None:
            raise RuntimeError(f'{arch}: early exit waiting for {marker}')
        time.sleep(.15)
    raise TimeoutError(f'{arch}: {marker}')


def slot_session(label, operations, expected_ready):
    log = evidence / f'{arch}-slots-{label}.serial.log'
    image = base / 'slots-test.img'
    master, slave = pty.openpty()
    tty.setraw(slave)
    extras = [
        '-device', 'virtio-gpu-pci,xres=1024,yres=768',
        '-device', 'virtio-serial-pci',
        '-chardev', f'serial,id=agent,path={os.ttyname(slave)}',
        '-device', 'virtserialport,chardev=agent,name=org.zunoos.abqa',
        '-fsdev', f'local,id=fixtures,path={base / "bundles"},security_model=none,readonly=on',
        '-device', 'virtio-9p-pci,fsdev=fixtures,mount_tag=a33bundles',
    ]
    with tempfile.TemporaryDirectory(prefix='a33-slot-', dir='/private/tmp') as temporary:
        process = start(image, log, temporary, extras)
        try:
            sent = [0]
            for marker, command in operations:
                wait(process, log, marker, sent)
                os.write(master, command.encode() + b'\n')
            wait(process, log, 'reboot: Power down', sent)
            assert process.wait(timeout=60) == 0
        finally:
            stop(process)
            os.close(master)
            os.close(slave)
    raw = log.read_bytes()
    assert all(value.encode() not in raw for value in keys.values())
    observed = re.findall(rb'A33_READY slot=([AB]) phase=(overlap|retired)', raw)
    assert [(slot.decode(), phase.decode()) for slot, phase in observed] == expected_ready
    return log


def slots():
    first = slot_session('01', [
        ('A33_READY slot=A phase=overlap', 'CHECK'),
        ('A33_CHECK_DONE slot=A phase=overlap', 'ROTATE'),
        ('A33_READY slot=B phase=retired', 'CHECK'),
        ('A33_CHECK_DONE slot=B phase=retired', 'STOP'),
    ], [('A', 'overlap'), ('B', 'retired')])
    second = slot_session('02', [
        ('A33_READY slot=B phase=retired', 'CHECK'),
        ('A33_CHECK_DONE slot=B phase=retired', 'ROTATE'),
        ('A33_READY slot=A phase=retired', 'CHECK'),
        ('A33_CHECK_DONE slot=A phase=retired', 'STOP'),
    ], [('B', 'retired'), ('A', 'retired')])
    third = slot_session('03', [
        ('A33_READY slot=A phase=retired', 'CHECK'),
        ('A33_CHECK_DONE slot=A phase=retired', 'STOP'),
    ], [('A', 'retired')])
    assert b'A33_WORKER slot=A phase=overlap signer=rotation exit=0' in first.read_bytes()
    assert b'A33_WORKER slot=B phase=retired signer=rotation exit=0' in second.read_bytes()
    for log in (first, second, third):
        assert b'HEALTH_FAILED' not in log.read_bytes()
    (evidence / f'{arch}-slots.json').write_text(json.dumps({
        'architecture': arch, 'actual_installations': ['A to B', 'B to A'],
        'cold_restart_between_installs': True, 'final_A_verified_after_cold_restart': True,
        'logs': {path.name: sha(path) for path in (first, second, third)},
    }, indent=2) + '\n')


def rescue():
    result = {}
    for phase in ('overlap', 'retired'):
        image = base / f'rescue-{phase}.img'
        log = evidence / f'{arch}-rescue-{phase}.serial.log'
        expected = {'old': 0 if phase == 'overlap' else 2, 'new': 0, 'update-role': 2, 'wrong-arch': 2}
        with tempfile.TemporaryDirectory(prefix='a33-rescue-', dir='/private/tmp') as temporary:
            process = start(image, log, temporary, readonly=True)
            try:
                wait(process, log, 'ZUNO_RESCUE# ')
                serial_send(process, 'stty -echo')
                time.sleep(.4)
                for signer, code in expected.items():
                    marker = f'A33_RESCUE signer={signer} exit={code}'
                    serial_send(process, f'zuno-rescue-verify verify-rescue-pin /opt/a33-signatures/{signer}.cms; '
                                         f'printf "A33_RESCUE signer={signer} exit=%s\\n" "$?"')
                    wait(process, log, marker, timeout=60)
                serial_send(process, 'zuno-provision --help; poweroff -f')
                wait(process, log, 'reboot: Power down')
                assert process.wait(timeout=60) == 0
            finally:
                stop(process)
        raw = log.read_bytes()
        assert raw.count(b'ZUNO_TRUST RESCUE_PIN_VERIFIED') == sum(code == 0 for code in expected.values()) + 1
        assert raw.count(b'ZUNO_TRUST REFUSED cms-chain-signature-time-crl') == sum(code != 0 for code in expected.values())
        assert b'Disk unlock:' not in raw
        result[phase] = {'signer_exit_codes': expected, 'logs': {log.name: sha(log)}, 'media_sha256': sha(image)}
    (evidence / f'{arch}-rescue.json').write_text(json.dumps({
        'architecture': arch, 'network_or_host_shares': False, 'policies': result,
    }, indent=2) + '\n')


def rescue_gate():
    """Exercise the ordinary provisioner entry point with bad media on a read-only boot."""
    log = evidence / f'{arch}-rescue-gate.serial.log'
    image = base / 'rescue-retired.img'
    with tempfile.TemporaryDirectory(prefix='a33-rescue-gate-', dir='/private/tmp') as temporary:
        process = start(image, log, temporary, readonly=True)
        try:
            wait(process, log, 'ZUNO_RESCUE# ')
            serial_send(process, 'stty -echo')
            time.sleep(.4)
            for case, prepare, cleanup in (
                ('revoked', 'mount --bind /opt/a33-signatures/old.cms /etc/zunoos/install-source.pin.cms',
                 'umount /etc/zunoos/install-source.pin.cms'),
                ('empty-crl', ': > /run/a33-empty.crl && mount --bind /run/a33-empty.crl /usr/lib/zunoos/trust/rescue/crl.pem',
                 'umount /usr/lib/zunoos/trust/rescue/crl.pem'),
            ):
                serial_send(process, f'{prepare} && {{ zuno-provision --help; result=$?; '
                                     f'{cleanup} && printf "A33_RESCUE_GATE {case} exit=%s\\n" "$result"; }}')
                wait(process, log, f'A33_RESCUE_GATE {case} exit=2', timeout=60)
            serial_send(process, 'zuno-provision --help; poweroff -f')
            wait(process, log, 'reboot: Power down')
            assert process.wait(timeout=60) == 0
        finally:
            stop(process)
    raw = log.read_bytes()
    assert raw.count(b'Usage: zuno-provision') == 1
    assert raw.count(b'ZUNO_TRUST RESCUE_PIN_VERIFIED') == 1
    assert b'ZUNO_TRUST REFUSED cms-chain-signature-time-crl' in raw
    assert b'ZUNO_TRUST REFUSED crl-parse' in raw and b'Disk unlock:' not in raw
    (evidence / f'{arch}-rescue-gate.json').write_text(json.dumps({
        'architecture': arch, 'logs': {log.name: sha(log)},
        'revoked_signer_exit': 2, 'empty_crl_exit': 2,
        'restored_original_policy_allows_entry_point': True,
    }, indent=2) + '\n')


if mode == 'slots':
    slots()
elif mode == 'rescue':
    rescue()
else:
    rescue_gate()
print('A33_QEMU_PASS', arch, mode, flush=True)
