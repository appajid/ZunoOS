#!/usr/bin/env python3
"""Boot the self-contained rescue candidate, then test its exported installation."""
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path


ROOT = Path('evidence/a3.2-integrated-r1')
OPERATOR = Path('tests/a32-integrated-r1/operator-checks.sh')
DESKTOP = Path('scripts/run-c3-desktop-r2.py')


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def run(arch):
    arm = arch == 'arm64'
    directory = Path(f'build/a32-integrated-r1/{arch}').resolve()
    media = json.loads((ROOT / f'{arch}-media.json').read_text())
    keys = json.loads(Path('config/c2-credentials.local.json').read_text())[arch]
    assert media['architecture'] == arch
    rescue = directory / 'rescue.img'
    image = directory / 'installed-test.img'
    serial = ROOT / f'{arch}-rescue.serial.log'
    assert not serial.exists()
    for private in (directory / 'work.img', image):
        assert private.stat().st_mode & 0o077 == 0
    with tempfile.TemporaryDirectory(prefix='a32-integrated-', dir='/private/tmp') as tmp:
        command = [
            'qemu-system-aarch64' if arm else 'qemu-system-x86_64',
            '-machine', 'virt' if arm else 'q35', '-accel', 'hvf' if arm else 'tcg',
            '-cpu', 'host' if arm else 'max', '-m', '1024', '-smp', '2',
            '-nographic', '-monitor', 'none', '-nic', 'none',
            '-drive', f'file={rescue},format=raw,if=virtio,readonly=on',
            '-drive', f'file={directory / "work.img"},format=raw,if=virtio,discard=unmap,detect-zeroes=unmap',
            '-drive', f'file={image},format=raw,if=virtio,discard=unmap,detect-zeroes=unmap',
            '-object', 'rng-random,id=rng,filename=/dev/urandom', '-device', 'virtio-rng-pci,rng=rng',
        ]
        if arm:
            firmware = Path('/opt/homebrew/share/qemu')
            variables = Path(tmp) / 'vars.fd'
            subprocess.run(['cp', str(firmware / 'edk2-arm-vars.fd'), str(variables)], check=True)
            command += ['-drive', f'if=pflash,unit=0,format=raw,readonly=on,file={firmware}/edk2-aarch64-code.fd',
                        '-drive', f'if=pflash,unit=1,format=raw,file={variables}']
        with serial.open('xb') as output:
            process = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=output, stderr=output)
        started = time.monotonic()

        def wait(marker, timeout=900):
            deadline = time.monotonic() + timeout
            while time.monotonic() < deadline:
                log = serial.read_text(errors='replace')
                if re.search(r'A32_INTEGRATED_EXIT=[1-9]', log):
                    raise RuntimeError(f'{arch} rescue operator check failed before {marker}')
                if marker in log:
                    return
                if process.poll() is not None:
                    raise RuntimeError(f'{arch} rescue VM exited before {marker}')
                time.sleep(.15)
            raise TimeoutError(marker)

        def send(line):
            process.stdin.write((line + '\n').encode())
            process.stdin.flush()

        try:
            wait('ZUNO_RESCUE# ')
            ready = time.monotonic() - started
            send('stty -echo')
            time.sleep(.5)
            send("cat > /run/a32-checks.sh <<'A32_PAYLOAD'")
            for line in OPERATOR.read_text().splitlines():
                send(line)
                time.sleep(.035)
            send('A32_PAYLOAD')
            send(f'stty echo; sh /run/a32-checks.sh {media["retained_template_sha256"]} {media["grub_cfg_sha256"]}')
            for prompt, key in (
                ('Disk unlock: ', 'disk'), ('Confirm disk unlock: ', 'disk'),
                ('Recovery: ', 'recovery'), ('Confirm recovery: ', 'recovery'),
                ('Desktop password: ', 'login'), ('Confirm desktop password: ', 'login'),
                ('A32 note disk unlock: ', 'disk'),
            ):
                wait(prompt)
                send(keys[key])
                print(arch, 'completed prompt', prompt.strip(), flush=True)
            wait('A32_INTEGRATED_INSTALL_PASS')
            assert process.wait(timeout=120) == 0
        finally:
            if process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait(timeout=10)
            assert all(value.encode() not in serial.read_bytes() for value in keys.values())
    log = serial.read_text(errors='replace')
    for marker in ('A32_STALE_PIN_REFUSED', f'M12_INSTALL_COMPLETE arch={arch}',
                   'A32_EXPLICIT_SCHEMA_RESTORED', 'A32_INTEGRATED_INSTALL_PASS',
                   'reboot: Power down', f'A32_CANDIDATE_PIN {arch} {media["template_sha256"]}'):
        assert marker in log, (arch, marker)
    samples = {key: int(value) for key, value in re.findall(r'^(MemTotal|MemAvailable):\s+(\d+) kB', log, re.M)}
    assert set(samples) == {'MemTotal', 'MemAvailable'}
    (ROOT / f'{arch}-rescue-runtime.json').write_text(json.dumps({
        'architecture': arch, 'rescue_sha256': media['rescue_sha256'],
        'template_sha256': media['template_sha256'], 'serial_sha256': sha(serial),
        'operator_sha256': sha(OPERATOR), 'rescue_prompt_wall_seconds': round(ready, 3),
        'rescue_prompt_memory_kib': samples, 'physical_ARM64': 'pending',
    }, indent=2) + '\n')
    subprocess.run([sys.executable, str(DESKTOP), arch, str(image),
                    str(directory / 'desktop-test.qcow2'), str(ROOT / arch)], check=True)


if __name__ == '__main__':
    assert len(sys.argv) == 2 and sys.argv[1] in ('amd64', 'arm64')
    os.umask(0o077)
    run(sys.argv[1])
