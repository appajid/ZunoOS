#!/usr/bin/env python3
"""Verify a ZunoOS Managed Alpha package against independently enrolled trust."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import tempfile

ARCHES = ('amd64', 'arm64')
MEDIA = {
    f'media/{arch}/managed-alpha-{name}': (arch, kind)
    for arch in ARCHES
    for name, kind in (('update.raucb', 'rauc-verity-update'), ('rescue.img', 'rescue-image'))
}
MAX_INDEX = 256 * 1024
MAX_MEDIA = 8 * 1024**3


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read_small(path, limit):
    require(path.is_file() and not path.is_symlink() and 0 < path.stat().st_size <= limit,
            f'Missing or invalid input: {path.name}')
    return path.read_bytes()


def ssl(openssl, *args, data=b''):
    run = subprocess.run([openssl, *map(str, args)], input=data, capture_output=True)
    require(run.returncode == 0, f'OpenSSL {args[0]} verification failed')
    return run.stdout


def parse_object(pairs):
    result = {}
    for name, value in pairs:
        require(name not in result, f'Duplicate index field: {name}')
        result[name] = value
    return result


def digest(data):
    return hashlib.sha256(data).hexdigest()


def check_index_bytes(openssl, index_bytes, signature, enrolment, expected):
    enrolment_manifest = read_small(enrolment / 'enrollment.txt', 16384)
    require(re.fullmatch(r'[0-9a-f]{64}', expected) and digest(enrolment_manifest) == expected,
            'Public enrollment differs from the independently recorded SHA-256')
    lines = enrolment_manifest.splitlines()
    require(lines[:3] == [
        b'ZUNOOS_ENROLLMENT_V1', b'channel=managed-alpha', b'architectures=amd64,arm64',
    ], 'Enrollment is for a different release channel')
    paths = [enrolment / 'bootstrap' / filename for filename in ('ca.pem', 'leaf.pem', 'crl.pem')]
    require(not (enrolment / 'bootstrap').is_symlink(), 'Bootstrap trust directory is a symlink')
    trusted = []
    for path in paths:
        blob = read_small(path, 16384)
        entry = f'{digest(blob)}  bootstrap/{path.name}'.encode()
        require(lines.count(entry) == 1, f'Enrollment does not bind bootstrap {path.name}')
        trusted.append(blob)

    # Run verification from snapshots of the exact public bytes validated above.
    with tempfile.TemporaryDirectory(prefix='zuno-alpha-index-') as temporary:
        work = Path(temporary)
        ca, leaf, crl = [work / p.name for p in paths]
        for path, blob in zip((ca, leaf, crl), trusted):
            path.write_bytes(blob)
        doc = work / 'release-index.json'
        doc.write_bytes(index_bytes)
        eku = ssl(openssl, 'x509', '-in', leaf, '-noout', '-ext', 'extendedKeyUsage')
        require(b'Extended Key Usage: critical' in eku and eku.splitlines()[-1].strip() == b'Code Signing',
                'Bootstrap signer has the wrong certificate purpose')
        ssl(openssl, 'verify', '-x509_strict', '-check_ss_sig', '-crl_check', '-trusted', ca,
            '-CRLfile', crl, leaf)
        cms = ssl(openssl, 'cms', '-cmsout', '-inform', 'DER', '-print', data=signature)
        require(b'contentType: pkcs7-signedData' in cms and b'eContent: <ABSENT>' in cms
                and b'algorithm: sha256' in cms, 'Expected a detached SHA-256 CMS signature')
        verified = ssl(openssl, 'cms', '-verify', '-binary', '-inform', 'DER', '-content', doc,
                       '-nointern', '-no-CApath', '-no-CAstore', '-x509_strict',
                       '-purpose', 'any', '-certfile', leaf, '-CAfile', ca, data=signature)
        require(verified == index_bytes, 'Signature does not bind the exact index bytes')


def verify(package, enrolment, expected, openssl):
    require(not enrolment.resolve().is_relative_to(package.resolve()),
            'Use enrolled public trust obtained separately from the package')
    index_bytes = read_small(package / 'release-index.json', MAX_INDEX)
    signature = read_small(package / 'release-index.cms', 65536)
    check_index_bytes(openssl, index_bytes, signature, enrolment, expected)
    index = json.loads(index_bytes, object_pairs_hook=parse_object)
    require(set(index) == {'schema', 'candidate', 'channel', 'version', 'track',
                           'enrollment_sha256', 'source_inventory_sha256', 'artifacts'},
            'Invalid release index fields')
    require(type(index['schema']) is int and index['schema'] == 1
            and index['channel'] == 'managed-alpha' and index['track'] == 'qemu-alpha'
            and index['enrollment_sha256'] == expected, 'Wrong release index policy')
    require(re.fullmatch(r'[0-9a-z-]{1,80}', index['candidate'])
            and re.fullmatch(r'[0-9]{1,6}\.[0-9]{1,6}\.[0-9]{1,6}', index['version']),
            'Invalid candidate identity or version')
    require(re.fullmatch(r'[0-9a-f]{64}', index['source_inventory_sha256']), 'Invalid source inventory pin')
    artifacts = index['artifacts']
    require(isinstance(artifacts, list) and len(MEDIA) <= len(artifacts) <= 96, 'Invalid artifact inventory')
    result = {}
    for row in artifacts:
        require(set(row) == {'path', 'arch', 'kind', 'bytes', 'sha256'}, 'Invalid artifact fields')
        name = row['path']
        require(name not in result and re.fullmatch(r'[A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)+', name)
                and all(part not in ('.', '..') for part in name.split('/')), 'Invalid or repeated artifact path')
        identity = row['arch'], row['kind']
        if name in MEDIA:
            require(identity == MEDIA[name], f'Wrong role or architecture for {name}')
        else:
            require(name.startswith(('docs/', 'evidence/', 'inventory/')) and identity == ('all', 'support'),
                    f'Unexpected package artifact {name}')
        path = package / name
        require(path.resolve().is_relative_to(package.resolve()) and
                all(not (package / Path(*name.split('/')[:i])).is_symlink()
                    for i in range(1, len(name.split('/')) + 1)), f'Artifact path is unsafe: {name}')
        size, fingerprint = row['bytes'], row['sha256']
        require(type(size) is int and 0 < size <= MAX_MEDIA and re.fullmatch(r'[0-9a-f]{64}', fingerprint),
                f'Invalid artifact size or hash: {name}')
        require(path.is_file() and path.stat().st_size == size, f'Artifact size does not match: {name}')
        with path.open('rb') as blob:
            require(hashlib.file_digest(blob, 'sha256').hexdigest() == fingerprint,
                    f'Artifact SHA-256 does not match: {name}')
        result[name] = fingerprint
    require(set(MEDIA) <= result.keys()
            and result.get('inventory/source-inventory.json') == index['source_inventory_sha256'],
            'Missing package media or source inventory')
    return {'candidate': index['candidate'], 'verified_artifacts': len(result)}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--package', type=Path, required=True)
    parser.add_argument('--enrollment', type=Path, required=True)
    parser.add_argument('--expected-enrollment-sha256', required=True)
    parser.add_argument('--openssl', default='openssl')
    args = parser.parse_args()
    try:
        print(json.dumps(verify(args.package, args.enrollment, args.expected_enrollment_sha256, args.openssl)))
    except (OSError, ValueError, TypeError, KeyError, AttributeError) as error:
        parser.exit(2, f'ZunoOS release verification refused: {error}\n')
