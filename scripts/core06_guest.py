"""Check a frozen Managed Alpha package from amd64 and arm64 QEMU stages."""
import argparse
import base64
import hashlib
import json
from pathlib import Path
import re
import subprocess
import time

ARCHES = ('amd64', 'arm64')
CHECK = Path(__file__).with_name('core06_guest.sh')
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
    marker = {'1319-r1':'ZUNO_1319_R1','1319-r2':'ZUNO_1319_R2','1319-r3':'ZUNO_1319_R3','1319-r4':'ZUNO_1319_R4','1319-r5':'ZUNO_1319_R5'}[args.candidate]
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
    if args.phase == 'preflight':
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
    if args.phase == 'preflight':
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


