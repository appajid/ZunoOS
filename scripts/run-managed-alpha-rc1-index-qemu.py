"""Check a frozen Managed Alpha package from amd64 and arm64 QEMU stages."""
import argparse
import base64
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import re
import subprocess
import time

ARCHES = ('amd64', 'arm64')
CHECK = Path(__file__).with_name('verify-managed-alpha-rc1-guest.sh')
MEDIA = {'managed-alpha-update.raucb', 'managed-alpha-rescue.img'}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def share(name, path):
    path = path.resolve()
    if not path.is_dir() or ',' in str(path):
        raise ValueError(f'Invalid share path: {path}')
    return ['-virtfs', f'local,path={path},mount_tag={name},security_model=none,readonly=on']


def run(arch, stage, args, signature, checksums_sha):
    arm = arch == 'arm64'
    marker = {'1316-r1':'ZUNO_1316_R1','1314-r1':'ZUNO_1314_R1','1313-r1':'ZUNO_1313_R1','1312-r2':'ZUNO_1312_R2','1312-r1':'ZUNO_1312_R1','1311-r1':'ZUNO_1311_R1','rc2-r2':'ZUNO_RC2_R2','rc1':'ZUNO_RC1'}[args.candidate]
    log = args.evidence / f'{arch}.serial.log'
    command = [
        'qemu-system-aarch64' if arm else 'qemu-system-x86_64',
        '-machine', 'virt' if arm else 'q35', '-accel', 'hvf' if arm else 'tcg',
        '-cpu', 'host' if arm else 'max', '-m', '768', '-smp', '2',
        '-kernel', str(stage / 'vmlinuz'), '-initrd', str(stage / 'initrd.img'),
        '-append', f'root=/dev/vda{"" if arm else "1"} rw rootfstype=ext4 '
                   f'console={"ttyAMA0" if arm else "ttyS0"} init=/bin/bash loglevel=3',
        '-drive', f'file={stage}/retry-stage.img,format=raw,if=virtio,snapshot=on',
        '-nographic', '-monitor', 'none', '-nic', 'none',
        *share('index-package', args.package), *share('enrolled-public', args.enrollment),
    ]
    if args.candidate == '1316-r1' and args.phase == 'preflight':
        # Independent offline check, with the installer as a second read-only disk.
        image = args.package/'media'/arch/'managed-alpha-rescue.img'
        # Do not mix implicit -drive devices and -device. Use the same PCI bus
        # on both targets, with the disposable stage first, before the installer.
        n = command.index('-drive')
        command[n:n+2] = [
            '-drive', f'file={stage}/retry-stage.img,format=raw,if=none,id=stage,snapshot=on',
            '-device', 'virtio-blk-pci,drive=stage,addr=0x6,serial=zuno-stage',
            '-drive', f'file={image},format=raw,if=none,id=installer,readonly=on',
            '-device', 'virtio-blk-pci,drive=installer,addr=0x7,serial=zuno-installer',
        ]
    with log.open('xb') as output:
        guest = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=output, stderr=output)

        def send(value):
            guest.stdin.write(value + b'\n')
            guest.stdin.flush()

        def wait(pattern, timeout):
            deadline = time.monotonic() + timeout
            while time.monotonic() < deadline:
                transcript = log.read_bytes().replace(b'\r', b'')
                if re.search(pattern, transcript):
                    return transcript
                if guest.poll() is not None:
                    break
                time.sleep(.25)
            raise RuntimeError(f'{arch} did not reach {pattern!r}; see {log}')

        def send_file(name, data):
            send(f"base64 -d > /run/zuno-rc1/{name} <<'END_PUBLIC'".encode())
            encoded = base64.b64encode(data)
            for offset in range(0, len(encoded), 512):
                send(encoded[offset:offset + 512])
            send(b'END_PUBLIC')

        try:
            wait(rb'root@[^\n]*#', 120)
            send(b"stty -echo && mkdir -p /run/zuno-rc1 /mnt/alpha-package /mnt/enrolled-public && "
                 b"mount -t 9p -o trans=virtio,version=9p2000.L,ro index-package /mnt/alpha-package && "
                 b"mount -t 9p -o trans=virtio,version=9p2000.L,ro enrolled-public /mnt/enrolled-public && "
                 b"printf '\\nZUNO_RC1_SHARES_READY\\n'")
            wait(rb'(?m)^ZUNO_RC1_SHARES_READY$', 30)
            send_file('verify.sh', CHECK.read_bytes())
            if signature:
                send_file('release-index.cms', signature)
            send(f'bash /run/zuno-rc1/verify.sh {arch} {args.expected_index_sha256} {checksums_sha} '
                 f'{args.expected_enrollment_sha256} {args.phase} {marker}; '
                 'printf "ZUNO_RC1_EXIT=%s\\n" "$?"'.encode())
            transcript = wait(rb'(?m)^ZUNO_RC1_EXIT=[0-9]+$', 1200)
        finally:
            if guest.poll() is None:
                guest.terminate()
                try:
                    guest.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    guest.kill()
                    guest.wait()
            guest.stdin.close()
    required = {f'{marker}_CONTENT_VERIFIED {arch} {args.phase}'.encode(), b'ZUNO_RC1_EXIT=0'}
    if args.candidate == '1316-r1' and args.phase == 'preflight':
        required.add(f'{marker}_READONLY_EXT4_VERIFIED {arch}'.encode())
    paths = [f'media/{arch}/{name}' for name in sorted(MEDIA)]
    required.update(f'{name}: OK'.encode() for name in paths)
    if args.phase == 'signed':
        required.update({f'{marker}_PRODUCTION_INDEX_VERIFIED {arch} {args.expected_index_sha256}'.encode(),
                         f'{marker}_ALTERED_INDEX_REFUSED {arch}'.encode()})
    else:
        required.add(f'{marker}_WAITING_FOR_PRODUCTION_SIGNATURE {arch}'.encode())
    if not required <= set(transcript.splitlines()):
        raise RuntimeError(f'{arch} verification failed; see {log}')
    print(f'{arch} {args.phase} package checks passed', flush=True)
    return {'arch': arch, 'phase': args.phase, 'media': paths, 'serial_sha256': sha(log.read_bytes())}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('package', 'enrollment', 'build', 'evidence'):
        parser.add_argument(f'--{name}', type=Path, required=True)
    parser.add_argument('--expected-index-sha256', required=True)
    parser.add_argument('--expected-enrollment-sha256', required=True)
    parser.add_argument('--signature', type=Path)
    parser.add_argument('--candidate', choices=('rc1', 'rc2-r2', '1311-r1', '1312-r1', '1312-r2', '1313-r1', '1314-r1', '1316-r1'), default='rc1')
    parser.add_argument('--phase', choices=('preflight', 'signed'), required=True)
    args = parser.parse_args()
    if (args.signature is not None) != (args.phase == 'signed'):
        parser.error('A signature is required only for the signed phase')
    index = (args.package / 'release-index.json').read_bytes()
    if sha(index) != args.expected_index_sha256:
        parser.error('The index differs from the reviewed bytes')
    if sha((args.enrollment / 'enrollment.txt').read_bytes()) != args.expected_enrollment_sha256:
        parser.error('Unexpected independently enrolled trust')
    document = json.loads(index)
    if args.candidate == 'rc2-r2' and (document['candidate'], document['version']) != (
        'managed-alpha-1-3-1-qemu-rc2-r2', '1.3.1',
    ):
        parser.error('Unexpected RC2 revision 2 index identity')
    if args.candidate == '1311-r1' and (document['candidate'], document['version']) != ('managed-alpha-1-3-11-qemu-storage-r1', '1.3.11'):
        parser.error('Unexpected 1.3.11 index identity')
    if args.candidate in ('1312-r1','1312-r2') and (document['candidate'], document['version']) != (
            'managed-alpha-1-3-12-qemu-'+args.candidate.split('-')[1], '1.3.12'):
        parser.error('Unexpected 1.3.12 index identity')
    if args.candidate == '1313-r1' and (document['candidate'], document['version']) != ('managed-alpha-1-3-13-qemu-r1', '1.3.13'):
        parser.error('Unexpected 1.3.13 index identity')
    if args.candidate == '1314-r1' and (document['candidate'], document['version']) != ('managed-alpha-1-3-14-qemu-r1', '1.3.14'):
        parser.error('Unexpected 1.3.14 index identity')
    if args.candidate == '1316-r1' and (document['candidate'], document['version']) != ('managed-alpha-1-3-16-qemu-r1', '1.3.16'):
        parser.error('Unexpected 1.3.16 index identity')
    index_rows = document['artifacts']
    projection = {row['path']: row['sha256'] for row in index_rows}
    projection['release-index.json'] = args.expected_index_sha256
    checksums = (args.package / 'SHA256SUMS').read_bytes()
    if checksums != ''.join(f'{digest}  {path}\n' for path, digest in sorted(projection.items())).encode():
        parser.error('The checksum projection differs from the frozen index')
    signature = args.signature.read_bytes() if args.signature else b''
    if args.signature and not 0 < len(signature) <= 65536:
        parser.error('Invalid CMS signature size')
    args.evidence.mkdir(mode=0o700)
    with ThreadPoolExecutor(max_workers=2) as pool:
        targets = list(pool.map(lambda arch: run(
            arch, (args.build / f'a32cleanup-r1-{arch}').resolve(), args, signature, sha(checksums),
        ), ARCHES))
    record = {'phase': args.phase, 'index_sha256': args.expected_index_sha256,
              'signature_sha256': sha(signature) if signature else None,
              'targets': targets, 'physical_arm64': 'pending', 'candidate': document['candidate']}
    (args.evidence / 'verification.json').write_text(json.dumps(record, indent=2) + '\n')


if __name__ == '__main__':
    main()
