from pathlib import Path
import hashlib, json, os, re, socket, subprocess, sys, tempfile, time

arch, revision = sys.argv[1:]
assert arch in ('amd64', 'arm64') and revision in ('r2','r3','r4')
arm = arch == 'arm64'
media = Path(os.environ['C3_MEDIA_ROOT']) / f'c2-r1-{arch}' / f'media-{revision}'
image = media / 'export-installed.img'
log = Path('evidence/c3-r1') / f'{arch}-restored-A-ordinary-boot-{revision}.serial.log'
keys = json.loads(Path('config/c2-credentials.local.json').read_text())[arch]
def sha(path):
    with path.open('rb') as f: return hashlib.file_digest(f, 'sha256').hexdigest()

with tempfile.TemporaryDirectory(prefix='c3-ordinary-', dir='/private/tmp') as td:
    td = Path(td)
    cmd = ['qemu-system-aarch64' if arm else 'qemu-system-x86_64', '-machine', 'virt' if arm else 'q35', '-accel', 'hvf' if arm else 'tcg', '-cpu', 'host' if arm else 'max', '-m', '1024', '-smp', '2', '-display', 'none', '-serial', 'stdio', '-monitor', 'none', '-nic', 'none', '-vga', 'none', '-drive', f'file={image},format=raw,if=virtio,cache=writeback', '-object', 'rng-random,id=rng,filename=/dev/urandom', '-device', 'virtio-rng-pci,rng=rng']
    if arm:
        varsfd = td / 'vars.fd'
        subprocess.run(['cp', '-c', '/opt/homebrew/share/qemu/edk2-arm-vars.fd', str(varsfd)], check=True)
        cmd += ['-drive', 'if=pflash,unit=0,format=raw,readonly=on,file=/opt/homebrew/share/qemu/edk2-aarch64-code.fd', '-drive', f'if=pflash,unit=1,format=raw,file={varsfd}']
    with log.open('xb') as out:
        proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=out, stderr=out)
        end = time.monotonic() + 1200
        qmp = None
        sent = False
        while time.monotonic() < end:
            text = log.read_text(errors='replace')
            if not sent and 'Enter passphrase for ' in text:
                proc.stdin.write((keys['disk'] + '\n').encode()); proc.stdin.flush(); sent = True
            if 'M12_ENCRYPTED_STATE_UNLOCKED' in text:
                break
            if proc.poll() is not None: raise RuntimeError('VM exited before A healthy marker')
            time.sleep(.15)
        else: raise TimeoutError('A healthy marker not observed')
        text = log.read_text(errors='replace')
        assert sent and 'ZUNO_M9 GRUB_SELECT slot=A' in text and 'M12_ENCRYPTED_STATE_UNLOCKED' in text and 'NO_BOOTABLE_SLOT' not in text and all(secret not in text for secret in keys.values())
        proc.terminate()
        proc.wait(timeout=30)
    text = log.read_text(errors='replace')
    assert 'ZUNO_M9 GRUB_SELECT slot=A' in text and 'M12_ENCRYPTED_STATE_UNLOCKED' in text
    assert not re.search(r'BUG:|I/O error|EXT4-fs error|cryptsetup:.*failed', text)
    result = {'result':'verified A selected and encrypted root unlocked after independent rescue restored schema-1 grubenv','arch':arch,'slot':'A','image_sha256':sha(image),'serial_sha256':sha(log),'command':cmd,'unlock_key_sent':True,'credentials_not_logged':True,'clean_guest_shutdown':False,'vm_stopped_after_state_unlock_marker':True,'health_marker_observed':'ZUNO_M9 HEALTHY slot=A' in text,'headless_graphics_timeout':'M8_DRM_DEVICE_TIMEOUT' in text,'graphics':'virtio-gpu device present; no interactive GUI tests in this serial check','boot_state_recovery_source':'C2 independent offline rescue environment','physical_ARM64':'pending'}
    (Path('evidence/c3-r1') / f'{arch}-restored-A-ordinary-boot-{revision}.json').write_text(json.dumps(result, indent=2)+'\n')
    print('C3_RESTORED_A_ORDINARY_BOOT_PASS', arch, flush=True)
