from pathlib import Path
import hashlib, json, os, re, subprocess, tempfile, time

ROOT = Path('/Volumes/Macintosh HD2/ZunoOS/private/C3-r1/schema-r1')
EVIDENCE = Path('evidence/c3-r1/schema-r1')
EVIDENCE.mkdir(parents=True, exist_ok=True)
credentials = json.loads(Path('config/c2-credentials.local.json').read_text())

def sha(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()

def run(arch, variant):
    arm = arch == 'arm64'
    image = ROOT / arch / f'{variant}.img'
    log = EVIDENCE / f'{arch}-{variant}.serial.log'
    assert image.is_file() and not log.exists()
    with tempfile.TemporaryDirectory(prefix='c3-schema-', dir='/private/tmp') as td:
        td = Path(td)
        cmd = ['qemu-system-aarch64' if arm else 'qemu-system-x86_64',
               '-machine', 'virt' if arm else 'q35', '-accel', 'hvf' if arm else 'tcg',
               '-cpu', 'host' if arm else 'max', '-m', '1024', '-smp', '2',
               '-display', 'none', '-serial', 'stdio', '-monitor', 'none',
               '-nic', 'none', '-vga', 'none', '-drive',
               f'file={image},format=raw,if=virtio,cache=writeback',
               '-object', 'rng-random,id=rng,filename=/dev/urandom',
               '-device', 'virtio-rng-pci,rng=rng']
        if arm:
            varsfd = td / 'vars.fd'
            subprocess.run(['cp', '-c', '/opt/homebrew/share/qemu/edk2-arm-vars.fd', str(varsfd)], check=True)
            cmd += ['-drive', 'if=pflash,unit=0,format=raw,readonly=on,file=/opt/homebrew/share/qemu/edk2-aarch64-code.fd',
                    '-drive', f'if=pflash,unit=1,format=raw,file={varsfd}']
        with log.open('xb') as out:
            proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=out, stderr=out)
            deadline = time.monotonic() + 900
            sent = False
            wanted = 'ZUNO_M9 UNSUPPORTED_STATE_SCHEMA schema=99 recovery_media_required=1' if variant == 'unknown' else 'M12_ENCRYPTED_STATE_UNLOCKED'
            try:
                while time.monotonic() < deadline:
                    text = log.read_text(errors='replace')
                    if variant != 'unknown' and not sent and 'Enter passphrase for ' in text:
                        proc.stdin.write((credentials[arch]['disk'] + '\n').encode())
                        proc.stdin.flush()
                        sent = True
                    if wanted in text:
                        break
                    if proc.poll() is not None:
                        raise RuntimeError(f'{arch}/{variant}: QEMU exited before expected marker')
                    time.sleep(.15)
                else:
                    raise TimeoutError(f'{arch}/{variant}: expected marker not observed')
            finally:
                if proc.poll() is None:
                    proc.terminate()
                    proc.wait(timeout=30)
    text = log.read_text(errors='replace')
    if variant == 'unknown':
        assert 'ZUNO_M9 GRUB_SELECT' not in text
        assert 'Enter passphrase for ' not in text
        assert 'M12_ENCRYPTED_STATE_UNLOCKED' not in text
        result = 'unknown explicit schema refused before slot selection and unlock'
    else:
        assert sent and 'ZUNO_M9 STATE_SCHEMA_ACCEPTED schema=1' in text
        assert 'ZUNO_M9 GRUB_SELECT slot=A' in text and 'M12_ENCRYPTED_STATE_UNLOCKED' in text
        assert 'UNSUPPORTED_STATE_SCHEMA' not in text and 'NO_BOOTABLE_SLOT' not in text
        result = 'schema accepted; A selected and encrypted root unlocked'
    assert all(secret not in text for secret in credentials[arch].values())
    assert not re.search(r'BUG:|I/O error|EXT4-fs error|cryptsetup:.*failed', text)
    record = {'result': result, 'architecture': arch, 'case': variant,
              'boot_state_schema': {'schema1': '1', 'legacy': 'absent', 'unknown': '99'}[variant],
              'image_sha256': sha(image), 'serial_sha256': sha(log),
              'unlock_credential_sent': sent, 'credentials_not_logged': True,
              'physical_ARM64': 'pending'}
    (EVIDENCE / f'{arch}-{variant}.json').write_text(json.dumps(record, indent=2) + '\n')
    print('C3_SCHEMA_PASS', arch, variant, flush=True)

for arch in ('amd64', 'arm64'):
    for variant in ('schema1', 'legacy', 'unknown'):
        run(arch, variant)

summary = {'result': 'all six schema cases passed', 'cases': 6,
           'architectures': {'amd64': ['schema1 accepted', 'legacy accepted', 'unknown rejected'],
                             'arm64': ['schema1 accepted', 'legacy accepted', 'unknown rejected']},
           'physical_ARM64': 'pending'}
(EVIDENCE / 'verified-results.json').write_text(json.dumps(summary, indent=2) + '\n')
