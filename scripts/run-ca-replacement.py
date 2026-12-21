"""Drive the installed A/B worker and standalone rescue CA replacement checks."""
import hashlib
import json
import os
from pathlib import Path
import pty
import shutil
import subprocess
import sys
import tempfile
import time
import tty


arch, mode = sys.argv[1:]
assert arch in ('amd64', 'arm64') and mode in ('slots', 'rescue')
arm = arch == 'arm64'
build = (Path('build/a33-ca-replacement-r1') / arch).resolve()
evidence = Path('evidence/a3.3-ca-replacement-r1')
keys = json.loads(Path('config/c2-credentials.local.json').read_text())[arch]


def sha(data):
    return hashlib.sha256(data).hexdigest()


def qemu(image, trace, temporary, extras=(), readonly=False):
    command = [
        'qemu-system-aarch64' if arm else 'qemu-system-x86_64',
        '-machine', 'virt' if arm else 'q35', '-accel', 'hvf' if arm else 'tcg',
        '-cpu', 'host' if arm else 'max', '-m', '1024', '-smp', '2',
        '-display', 'none', '-vga', 'none', '-monitor', 'none', '-serial', 'stdio', '-nic', 'none',
        '-drive', f'file={image},if=virtio,format=raw' + (',readonly=on' if readonly else ''),
        '-object', 'rng-random,id=rng,filename=/dev/urandom', '-device', 'virtio-rng-pci,rng=rng',
    ]
    if arm:
        firmware = Path('/opt/homebrew/share/qemu')
        variables = Path(temporary) / 'vars.fd'
        subprocess.run(['cp', str(firmware / 'edk2-arm-vars.fd'), str(variables)], check=True)
        command += ['-drive', f'if=pflash,unit=0,format=raw,readonly=on,file={firmware}/edk2-aarch64-code.fd',
                    '-drive', f'if=pflash,unit=1,format=raw,file={variables}']
    with trace.open('xb') as output:
        return subprocess.Popen(command + list(extras), stdin=subprocess.PIPE, stdout=output, stderr=output)


def terminate(process):
    if process.poll() is not None:
        return
    process.terminate()
    try:
        process.wait(timeout=10)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait(timeout=10)


def send(process, command):
    process.stdin.write((command + '\n').encode())
    process.stdin.flush()


def wait(process, trace, marker, since=0, unlocks=None, timeout=900):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        raw = trace.read_bytes()
        if unlocks is not None and raw.count(b'Enter passphrase for ') > unlocks[0]:
            send(process, keys['disk'])
            unlocks[0] += 1
        position = raw.find(marker.encode(), since)
        if position >= 0:
            print(arch, marker, flush=True)
            return position + len(marker)
        if process.poll() is not None:
            raise RuntimeError(f'Guest exited while waiting for {marker}')
        time.sleep(.15)
    raise TimeoutError(marker)


def approval(name):
    active = build / 'bundles/ca-replacement.cms'
    if name is None:
        active.unlink(missing_ok=True)
    else:
        partial = active.with_suffix('.partial')
        shutil.copyfile(build / 'authorizations' / f'{name}.cms', partial)
        partial.replace(active)


def check_log(trace):
    raw = trace.read_bytes()
    assert b'reboot: Power down' in raw and b'HEALTH_FAILED' not in raw
    assert all(secret.encode() not in raw for secret in keys.values())
    return raw


def slots():
    results = {}
    slot_sets = [
        ('01', [('READY', 'A', 'old', '', None),
                ('REJECT', 'A', 'old', 'file-open', None),
                ('REJECT', 'A', 'old', 'cms-chain-signature-time-crl', 'self'),
                ('REJECT', 'A', 'old', 'bootstrap-binding', 'wrong-arch'),
                ('REJECT', 'A', 'old', 'bootstrap-binding', 'wrong-payload'),
                ('ROTATE', 'A', 'old', '', 'bridge-old'),
                ('READY', 'B', 'new', '', None), ('CHECK', 'B', 'new', '', 'new-test'),
                ('STOP', 'B', 'new', '', None)]),
        ('02', [('READY', 'B', 'new', '', None), ('CHECK', 'B', 'new', '', 'new-test'),
                ('ROTATE', 'B', 'new', '', 'bridge-new'), ('READY', 'A', 'new', '', None),
                ('CHECK', 'A', 'new', '', 'new-test'), ('STOP', 'A', 'new', '', None)]),
        ('03', [('READY', 'A', 'new', '', None), ('CHECK', 'A', 'new', '', 'new-test'),
                ('STOP', 'A', 'new', '', None)]),
    ]
    for label, steps in slot_sets:
        trace = evidence / f'{arch}-slots-{label}.serial.log'
        with tempfile.TemporaryDirectory(prefix='zuno-ca-slots-', dir='/private/tmp') as folder:
            master, slave = pty.openpty()
            tty.setraw(slave)
            extras = [
                '-device', 'virtio-gpu-pci,xres=1024,yres=768', '-device', 'virtio-serial-pci',
                '-chardev', f'serial,id=agent,path={os.ttyname(slave)}',
                '-device', 'virtserialport,chardev=agent,name=org.zunoos.abqa',
                '-fsdev', f'local,id=proof,path={build / "bundles"},security_model=none,readonly=on',
                '-device', 'virtio-9p-pci,fsdev=proof,mount_tag=caproof',
            ]
            process = qemu(build / 'slots-test.img', trace, folder, extras)
            try:
                unlocks = [0]
                offset = 0
                for operation, slot, phase, reason, proof in steps:
                    if operation == 'READY':
                        offset = wait(process, trace, f'CA_QA_READY slot={slot} phase={phase}',
                                      offset, unlocks)
                        continue
                    approval(proof)
                    os.write(master, (operation + '\n').encode())
                    if operation == 'STOP':
                        break
                    end = wait(process, trace, f'CA_QA_DONE slot={slot} phase={phase} command={operation}',
                               offset, unlocks)
                    segment = trace.read_bytes()[offset:end]
                    if operation == 'REJECT':
                        assert f'ZUNO_TRUST REFUSED {reason}'.encode() in segment
                        assert b'TRUST_REFUSED inactive_slot_untouched=1' in segment
                        assert b'INSTALL_WORKER_COMPLETE' not in segment
                    elif operation == 'ROTATE':
                        assert b'BOOTSTRAP_UPDATE_AUTHORIZED' in segment and b'INSTALL_WORKER_COMPLETE verified_exit=0' in segment
                    else:
                        assert b'TRUST_REFUSED inactive_slot_untouched=1' in segment
                        assert b'cms-chain-signature-time-crl' in segment
                        assert b'BOOTSTRAP_UPDATE_AUTHORIZED' in segment and b'payload_verity=1' in segment
                    offset = end
                wait(process, trace, 'reboot: Power down', offset, unlocks)
                assert process.wait(timeout=60) == 0
            finally:
                terminate(process)
                os.close(master)
                os.close(slave)
        results[trace.name] = sha(check_log(trace))
    return {'architecture': arch, 'successive_installs': ['A to B', 'B to A'],
            'separate_cold_boots': 3, 'logs': results}


def rescue():
    record = json.loads((evidence / f'{arch}-rescue-signing.json').read_text())
    image = build / 'rescue-new.img'
    results = {}
    for phase, cred in (('old', 'old'), ('new', 'new')):
        trace = evidence / f'{arch}-rescue-{phase}.serial.log'
        with tempfile.TemporaryDirectory(prefix='zuno-ca-rescue-', dir='/private/tmp') as folder:
            extra = ['-drive', f'file={image},if=virtio,format=raw,readonly=on'] if phase == 'old' else []
            process = qemu(build / f'rescue-{phase}.img', trace, folder, extra, readonly=True)
            try:
                offset = wait(process, trace, 'ZUNO_RESCUE# ')
                send(process, 'stty -echo')
                time.sleep(.4)
                if phase == 'old':
                    for case, marker in (('self', 'cms-chain-signature-time-crl'),
                                         ('wrong-arch', 'bootstrap-binding'),
                                         ('wrong-digest', 'media-digest')):
                        send(process, f'zuno-verify-replacement-media /dev/vdb /opt/ca-replacement/rescue-{case}.cms; '
                                      f'printf "CA_RESCUE {case} exit=%s\\n" "$?"')
                        end = wait(process, trace, f'CA_RESCUE {case} exit=2', offset)
                        assert marker.encode() in trace.read_bytes()[offset:end]
                        offset = end
                    send(process, 'zuno-verify-replacement-media /dev/vdb /opt/ca-replacement/rescue-approve.cms')
                    offset = wait(process, trace, f'CA_REPLACEMENT_RESCUE_MEDIA_VERIFIED sha256={record["replacement_media_sha256"]}', offset)
                for candidate in ('old', 'new', 'update-role'):
                    expected = 0 if candidate == cred else 2
                    send(process, f'zuno-rescue-verify verify-rescue-pin /opt/ca-replacement/{candidate}.cms; '
                                  f'printf "CA_RESCUE pin={candidate} exit=%s\\n" "$?"')
                    offset = wait(process, trace, f'CA_RESCUE pin={candidate} exit={expected}', offset)
                send(process, 'zuno-provision --help; poweroff -f')
                wait(process, trace, 'reboot: Power down', offset)
                assert process.wait(timeout=60) == 0
            finally:
                terminate(process)
        raw = check_log(trace)
        assert raw.count(b'ZUNO_TRUST RESCUE_PIN_VERIFIED') == 2 and b'Disk unlock:' not in raw
        results[trace.name] = sha(raw)
    return {'architecture': arch, 'independent_media': True,
            'authorized_media_sha256': record['replacement_media_sha256'], 'logs': results}


result = slots() if mode == 'slots' else rescue()
(evidence / f'{arch}-{mode}.json').write_text(json.dumps(result, indent=2) + '\n')
print('CA_REPLACEMENT_QEMU_PASS', arch, mode, flush=True)
