#!/usr/bin/env python3
"""Sign a frozen Managed Alpha release index with its enrolled offline bootstrap leaf."""
import argparse
from getpass import getpass
from pathlib import Path
import json
import os
import runpy
import subprocess
import tempfile

VERIFY = runpy.run_path(str(Path(__file__).resolve().with_name('verify-managed-alpha-release.py')))
CANDIDATES = {
    '1316-r1': ('managed-alpha-1-3-16-qemu-r1', '1.3.16', 'release package revision 1', 'SIGN-1316'),
    '1314-r1': ('managed-alpha-1-3-14-qemu-r1', '1.3.14', 'release package revision 1', 'SIGN-1314'),
    '1313-r1': ('managed-alpha-1-3-13-qemu-r1', '1.3.13', 'release package revision 1', 'SIGN-1313'),
    '1312-r2': ('managed-alpha-1-3-12-qemu-r2', '1.3.12', 'picker-enabled installer revision 2', 'SIGN-1312-R2'),
    '1312-r1': ('managed-alpha-1-3-12-qemu-r1', '1.3.12', 'release package revision 1', 'SIGN-1312'),
    '1311-r1': ('managed-alpha-1-3-11-qemu-storage-r1', '1.3.11', 'storage revision 1', 'SIGN-1311'),
    'rc1': ('managed-alpha-1-3-0-qemu-rc1', '1.3.0', 'RC1', 'SIGN-RC1'),
    'rc2-r2': ('managed-alpha-1-3-1-qemu-rc2-r2', '1.3.1', 'RC2 revision 2', 'SIGN-RC2-R2'),
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('index', 'enrollment', 'custody', 'output'):
        parser.add_argument(f'--{name}', type=Path, required=True)
    parser.add_argument('--candidate', choices=CANDIDATES, default='rc1')
    parser.add_argument('--expected-index-sha256', required=True)
    parser.add_argument('--expected-enrollment-sha256', required=True)
    parser.add_argument('--openssl', default='/opt/homebrew/opt/openssl@3/bin/openssl')
    args = parser.parse_args()
    candidate, version, label, confirmation = CANDIDATES[args.candidate]
    os.umask(0o077)
    require, digest, ssl = VERIFY['require'], VERIFY['digest'], VERIFY['ssl']
    blob = VERIFY['read_small'](args.index, VERIFY['MAX_INDEX'])
    require(digest(blob) == args.expected_index_sha256, 'Release index differs from the reviewed hash')
    doc = json.loads(blob, object_pairs_hook=VERIFY['parse_object'])
    require(doc['candidate'] == candidate and doc['version'] == version
            and doc['channel'] == 'managed-alpha' and doc['track'] == 'qemu-alpha'
            and doc['enrollment_sha256'] == args.expected_enrollment_sha256, 'Wrong candidate or enrollment')
    require(not args.output.exists() and not args.output.is_symlink(), 'Choose a new CMS output path')
    local = args.custody / 'private/bootstrap'
    leaf, key = local / 'leaf.pem', local / 'leaf.key.pem'
    require(local.is_dir() and leaf.is_file() and key.is_file(),
            'Mount the original ZunoOS Keys image and check the custody path')
    public_leaf = args.enrollment / 'bootstrap/leaf.pem'
    manifest = VERIFY['read_small'](args.enrollment/'enrollment.txt', 16384)
    public_bytes = VERIFY['read_small'](public_leaf, 16384)
    require(digest(manifest) == args.expected_enrollment_sha256
            and f'{digest(public_bytes)}  bootstrap/leaf.pem'.encode() in manifest.splitlines(),
            'Public enrollment or bootstrap leaf does not match the reviewed hash')
    require(ssl(args.openssl, 'x509', '-in', leaf, '-outform', 'DER') ==
            ssl(args.openssl, 'x509', '-in', public_leaf, '-outform', 'DER'),
            'Offline bootstrap leaf differs from the enrolled public certificate')
    with open('/dev/tty'):
        pass
    print(f'Managed Alpha {version} QEMU {label}  |  Internal review candidate')
    print('Release index SHA-256:', args.expected_index_sha256)
    require(input(f'With the Mac offline, type {confirmation} to continue: ') == confirmation,
            'Signing was cancelled')
    unlock = getpass('Passphrase for bootstrap leaf (original passphrase #6): ')
    with tempfile.TemporaryDirectory(prefix='zuno-alpha-offline-sign-') as temp:
        snapshot = Path(temp) / 'release-index.json'
        snapshot.write_bytes(blob)
        command = [args.openssl, 'cms', '-sign', '-binary', '-nocerts', '-md', 'sha256',
                   '-in', str(snapshot), '-signer', str(leaf), '-inkey', str(key),
                   '-passin', 'stdin', '-outform', 'DER']
        result = subprocess.run(command, input=(unlock + '\n').encode(), capture_output=True)
        del unlock
        require(result.returncode == 0, 'Signing failed. Check the bootstrap leaf passphrase')
    VERIFY['check_index_bytes'](args.openssl, blob, result.stdout, args.enrollment,
                                args.expected_enrollment_sha256)
    with args.output.open('xb') as stream:
        stream.write(result.stdout)
        stream.flush()
        os.fsync(stream.fileno())
    require(args.output.read_bytes() == result.stdout, 'Public CMS read-back did not match')
    print('Public release-index CMS written and verified:', args.output)
    print('Public signature SHA-256:', digest(result.stdout))


if __name__ == '__main__':
    try:
        main()
    except (OSError, KeyError, ValueError) as error:
        raise SystemExit(f'ZunoOS release index signing stopped: {error}')
