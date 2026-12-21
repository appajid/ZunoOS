from pathlib import Path
import json, os, subprocess, sys, tempfile, time, hashlib

arch, revision = sys.argv[1:]
assert arch in ('arm64', 'amd64') and revision in ('r5',)
arm = arch == 'arm64'
E = Path('evidence/c2-r1')
root = Path(os.environ['C2_MEDIA_ROOT']) / f'c2-r1-{arch}' / f'media-{revision}'
work = root / 'work.img'
rescue = root / 'rescue.img'
installed = root / 'export-installed.img'
partial = root / 'export-recovered-interrupted.img'
exported = root / 'export-recovered.img'
log = E / f'{arch}-export-continuation-{revision}.serial.log'
assert all(p.exists() for p in (work, rescue, installed, partial, exported))
assert exported.stat().st_mode & 0o077 == 0

def sha(path):
    h = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(8 * 1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()

with tempfile.TemporaryDirectory(prefix='c2-export-', dir='/private/tmp') as td:
    t = Path(td)
    cmd = ['qemu-system-aarch64' if arm else 'qemu-system-x86_64',
           '-machine', 'virt' if arm else 'q35', '-accel', 'hvf' if arm else 'tcg',
           '-cpu', 'host' if arm else 'max', '-m', '1024', '-smp', '2',
           '-nographic', '-monitor', 'none', '-nic', 'none',
           '-drive', f'file={rescue},format=raw,if=virtio,readonly=on',
           '-drive', f'file={work},format=raw,if=virtio',
           '-drive', f'file={root / "unsupported.img"},format=raw,if=virtio',
           '-drive', f'file={installed},format=raw,if=virtio,readonly=on',
           '-drive', f'file={exported},format=raw,if=virtio',
           '-object', 'rng-random,id=rng,filename=/dev/urandom',
           '-device', 'virtio-rng-pci,rng=rng']
    if arm:
        vars_file = t / 'vars.fd'
        subprocess.run(['cp', '-c', '/opt/homebrew/share/qemu/edk2-arm-vars.fd', str(vars_file)], check=True)
        cmd += ['-drive', 'if=pflash,unit=0,format=raw,readonly=on,file=/opt/homebrew/share/qemu/edk2-aarch64-code.fd',
                '-drive', f'if=pflash,unit=1,format=raw,file={vars_file}']
    with log.open('xb') as out:
        proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=out, stderr=out)
        def wait(marker, seconds):
            end = time.monotonic() + seconds
            while marker not in log.read_text(errors='replace'):
                assert proc.poll() is None and time.monotonic() < end, marker
                time.sleep(.2)
        try:
            wait('ZUNO_RESCUE# ', 1200)
            proc.stdin.write(b"stty -echo; dd if=/work/recovered.img of=/dev/vde bs=4M conv=fsync status=none && sync && echo C2_RECOVERED_EXPORT_COMPLETE && poweroff -f\n")
            proc.stdin.flush()
            wait('C2_RECOVERED_EXPORT_COMPLETE', 1800)
            proc.wait(timeout=180)
            assert proc.returncode == 0
        finally:
            if proc.poll() is None:
                proc.terminate()
                proc.wait(timeout=20)

text = log.read_text(errors='replace')
assert 'reboot: Power down' in text and 'C2_RECOVERED_EXPORT_COMPLETE' in text
result = {'result': 'verified continuation of independent recovery export', 'arch': arch,
          'revision': revision, 'command': cmd, 'no_host_share_no_network': True,
          'prior_full_independent_matrix_log': sha(E / f'{arch}-independent-{revision}.serial.log'),
          'interrupted_export_preserved_sha256': sha(partial),
          'completed_recovered_export_sha256': sha(exported), 'clean_shutdown': True,
          'credential_bearing_media_mode_0600': True, 'physical_ARM64': 'pending'}
(E / f'{arch}-export-continuation-{revision}.json').write_text(json.dumps(result, indent=2) + '\n')
print('C2_RECOVERED_EXPORT_CONTINUATION_PASS', arch, revision, flush=True)
