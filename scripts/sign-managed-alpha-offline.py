#!/usr/bin/env python3
"""Sign reviewed Managed Alpha update manifests and rescue template pins offline."""
import argparse
from getpass import getpass
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile

ARCHES = ('amd64', 'arm64')
ROLES = ('update', 'rescue')


def files():
    for arch in ARCHES:
        yield arch, 'update', f'{arch}-update-manifest.raucm', f'{arch}-update.cms'
        yield arch, 'rescue', f'{arch}-rescue-template-pin.txt', f'{arch}-rescue.cms'


def ssl(openssl, *args, secret=None):
    result = subprocess.run(
        [openssl, *map(str, args)], capture_output=True,
        input=b'' if secret is None else (secret + '\n').encode(),
    )
    if result.returncode:
        raise RuntimeError(f'OpenSSL {args[0]} failed: {result.stderr.decode(errors="replace").strip()}')
    return result.stdout


def sha(data):
    return hashlib.sha256(data).hexdigest()


def sync_directory(path):
    descriptor = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def save_public_signatures(destination, proofs):
    with tempfile.TemporaryDirectory(prefix='.zuno-signatures-', dir=destination.parent) as temporary:
        staged = Path(temporary) / 'public'
        staged.mkdir()
        for name, signature in proofs.items():
            with (staged / name).open('xb') as output:
                output.write(signature)
                output.flush()
                os.fsync(output.fileno())
        sync_directory(staged)
        if destination.exists() or destination.is_symlink():
            raise FileExistsError(f'Public signature directory already exists: {destination}')
        staged.rename(destination)
        sync_directory(destination.parent)
    if {entry.name for entry in destination.iterdir()} != set(proofs):
        raise RuntimeError('Public export does not contain the expected signature files')
    for name, signature in sorted(proofs.items()):
        stored = (destination / name).read_bytes()
        if stored != signature:
            raise RuntimeError(f'Public signature read-back failed: {name}')
        print(f'{sha(stored)}  {name}')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ('packet', 'custody', 'output'):
        parser.add_argument(f'--{arg}', type=Path, required=True)
    parser.add_argument('--enrollment', type=Path, help='Verified copy of the public enrollment manifest')
    parser.add_argument('--expected-request-sha256', required=True)
    parser.add_argument('--openssl', default='openssl')
    args = parser.parse_args()
    os.umask(0o077)
    request_bytes = (args.packet / 'signing-request.json').read_bytes()
    if sha(request_bytes) != args.expected_request_sha256:
        parser.error('Signing request digest differs from the reviewed value')
    request = json.loads(request_bytes)
    update_purposes=('managed-alpha-qemu-notepad-update', 'managed-alpha-qemu-mousepad-update', 'managed-alpha-qemu-net-update', 'managed-alpha-qemu-gnumeric-update', 'managed-alpha-qemu-abiword-update', 'managed-alpha-qemu-drawing-update', 'managed-alpha-qemu-geany-update', 'managed-alpha-qemu-xarchiver-update', 'managed-alpha-qemu-a4-uninstall-update', 'managed-alpha-qemu-fresh-retention-update', 'managed-alpha-qemu-desktop-picker-update', 'managed-alpha-qemu-dpkg-backup-update',
                     'managed-alpha-qemu-full-personal-update', 'managed-alpha-qemu-android-registration-update',
                     'managed-alpha-qemu-android-installer-update')
    rescue_only = request['purpose'] == 'managed-alpha-qemu-1.3.10-rescue'
    if request['channel'] != 'managed-alpha' or not (rescue_only or request['purpose'] in ('managed-alpha-qemu-candidate', *update_purposes)):
        parser.error('Unexpected channel or signing purpose')
    roles = ('update',) if request['purpose'] in update_purposes else ROLES
    if rescue_only:
        roles = ('rescue',)
    items = [item for item in files() if item[1] in roles]
    if set(request['inputs']) != {item[2] for item in items} or set(request['leaf_der_sha256']) != set(roles):
        parser.error('Request file list or signing roles differ from the signing purpose')
    if not args.custody.is_dir():
        parser.error(f'Offline custody folder is missing: {args.custody}. Mount the original encrypted key image first.')
    enroll = args.enrollment or args.custody / 'public-enrollment' / 'enrollment.txt'
    if not enroll.is_file():
        parser.error(f'Public enrollment manifest is missing: {enroll}. Use --enrollment for the verified public copy.')
    if sha(enroll.read_bytes()) != request['enrollment_manifest_sha256']:
        parser.error('This packet does not match your offline enrollment')
    for role in roles:
        directory = args.custody / 'private' / role
        if not all((directory / name).is_file() for name in ('leaf.pem', 'leaf.key.pem')):
            parser.error(f'The enrolled {role} signer is missing from {directory}. Use the original custody folder.')
    out = args.output.resolve()
    if out.exists():
        parser.error('Choose a new directory for the public signatures')
    ssl(args.openssl, 'version')
    print('ZunoOS Managed Alpha QEMU candidate signing request')
    print(args.expected_request_sha256)
    reviewed = {}
    for arch, role, input_name, _ in items:
        data = (args.packet / input_name).read_bytes()
        if sha(data) != request['inputs'][input_name]:
            parser.error(f'Input digest mismatch: {input_name}')
        if role == 'update':
            compatible = f'compatible=zunoos-managed-alpha-{arch}-update'.encode()
            if compatible not in data.splitlines() or b'format=verity' not in data.splitlines():
                parser.error(f'Unexpected update manifest: {input_name}')
            version = {'managed-alpha-qemu-dpkg-backup-update': b'version=1.3.13',
                       'managed-alpha-qemu-full-personal-update': b'version=1.3.14',
                       'managed-alpha-qemu-android-registration-update': b'version=1.3.15',
                       'managed-alpha-qemu-android-installer-update': b'version=1.3.16'}.get(request['purpose'])
            if version and version not in data.splitlines():
                parser.error(f'Unexpected candidate version: {input_name}')
        elif not re.fullmatch(f'ZUNO_RESCUE_PIN_V1\n{arch} [0-9a-f]{{64}}\n'.encode(), data):
            parser.error(f'Unexpected rescue template pin: {input_name}')
        reviewed[input_name] = data
        print(f'{input_name}  {request["inputs"][input_name]}')
    for role in roles:
        leaf = args.custody / 'private' / role / 'leaf.pem'
        pin = sha(ssl(args.openssl, 'x509', '-in', leaf, '-outform', 'DER'))
        if pin != request['leaf_der_sha256'][role]:
            parser.error(f'The {role} signer does not match the approved enrollment')
    with open('/dev/tty'):
        pass
    if input('With the signing machine offline, type SIGN-ALPHA to continue: ') != 'SIGN-ALPHA':
        parser.error('Signing was not confirmed')
    proofs = {}
    for role in roles:
        unlock = getpass(f'Passphrase for {role} leaf: ')
        directory = args.custody / 'private' / role
        for _, expected_role, input_name, output_name in items:
            if expected_role != role:
                continue
            mode = ('-nodetach',) if role == 'update' else ()
            with tempfile.TemporaryDirectory(prefix='zuno-reviewed-') as workspace:
                content = Path(workspace) / 'content'
                content.write_bytes(reviewed[input_name])
                signature = ssl(
                    args.openssl, 'cms', '-sign', '-binary', '-md', 'sha256', *mode,
                    '-in', content, '-signer', directory / 'leaf.pem',
                    '-inkey', directory / 'leaf.key.pem', '-passin', 'stdin', '-outform', 'DER',
                    secret=unlock,
                )
                cms = Path(workspace) / 'signature.cms'
                cms.write_bytes(signature)
                detached = ('-content', content) if role == 'rescue' else ()
                decoded = ssl(args.openssl, 'cms', '-verify', '-binary', '-inform', 'DER',
                              '-in', cms, '-nointern', '-certfile', directory / 'leaf.pem',
                              '-noverify', *detached)
                if decoded != reviewed[input_name]:
                    raise ValueError(f'Signed bytes differ from reviewed input: {input_name}')
                proofs[output_name] = signature
        del unlock
    save_public_signatures(out, proofs)
    print(f'{len(proofs)} public signatures written and read-back verified in {out}')


if __name__ == '__main__':
    main()
