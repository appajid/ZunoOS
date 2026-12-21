#!/usr/bin/env python3
"""Verify public evidence returned by the offline ZunoOS custody rehearsal."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess

ROLES = ('update', 'rescue', 'bootstrap')
KINDS = ('ca', 'leaf')
OPENSSL = '/opt/homebrew/opt/openssl@3/bin/openssl'


def public_bytes(path):
    if path.is_symlink() or not path.is_file() or not 0 < path.stat().st_size <= 65536:
        raise ValueError(f'Expected a small public file at {path}')
    result = path.read_bytes()
    if b'PRIVATE KEY' in result:
        raise ValueError('The public evidence must contain only the receipt and public signatures')
    return result


def ssl(*args, data=b''):
    return subprocess.run([OPENSSL, *map(str, args)], input=data, capture_output=True,
                          check=True).stdout


def verify(kit, exchange, expected):
    request = json.loads(public_bytes(kit / 'request.json'))
    record = json.loads(public_bytes(exchange / 'backup-public.json'))
    evidence = exchange / 'recovery'
    if evidence.is_symlink() or {p.name for p in evidence.iterdir()} != {
        'recovery-receipt.json', *(f'{role}-recovery.cms' for role in ROLES),
    }:
        raise ValueError('Recovery folder must contain the receipt and its three public proofs')
    receipt_path = evidence / 'recovery-receipt.json'
    receipt_data = public_bytes(receipt_path)
    receipt = json.loads(receipt_data)
    for name in ('backup_sha256', 'archive_sha256', 'recipient_der_sha256'):
        if not re.fullmatch(r'[0-9a-f]{64}', receipt[name]) or receipt[name] != record[name]:
            raise ValueError(f'Invalid or inconsistent custody digest: {name}')
    if record['backup_sha256'] != expected:
        raise ValueError('Backup SHA-256 differs from the offline custodian record')
    if receipt['challenge'] != request['challenge'] or record['challenge'] != request['challenge']:
        raise ValueError('Recovery evidence belongs to a different commissioning challenge')
    if receipt['enrolled_keys_matched'] != [f'{role}/{kind}' for role in ROLES for kind in KINDS]:
        raise ValueError('Expected a recovery match for all six enrolled keys')
    for field in ('tampered_ciphertext_refused', 'backup_read_only', 'original_signer_disconnected_attested'):
        if receipt[field] is not True:
            raise ValueError(f'Required recovery check is missing: {field}')
    if receipt['schema'] != 1 or record['schema'] != 1 or receipt['physical_arm64'] != 'pending':
        raise ValueError('Unexpected custody evidence schema or testing scope')

    recipient = ssl('x509', '-outform', 'DER', data=public_bytes(exchange / 'recipient.crt'))
    if hashlib.sha256(recipient).hexdigest() != receipt['recipient_der_sha256']:
        raise ValueError('Recovery recipient certificate does not match the receipt')
    for role in ROLES:
        ca, leaf = (kit / role / f'{kind}.pem' for kind in KINDS)
        for kind, cert in zip(KINDS, (ca, leaf)):
            der = ssl('x509', '-outform', 'DER', data=public_bytes(cert))
            if hashlib.sha256(der).hexdigest() != request['certificate_pins'][role][f'{kind}_der_sha256']:
                raise ValueError(f'Unexpected enrolled certificate for {role} {kind}')
        ssl('verify', '-x509_strict', '-check_ss_sig', '-crl_check', '-trusted', ca,
            '-CRLfile', kit / role / 'crl.pem', leaf)
        proof = public_bytes(evidence / f'{role}-recovery.cms')
        content = ssl('cms', '-verify', '-binary', '-inform', 'DER', '-content', receipt_path,
                      '-purpose', 'any', '-nointern', '-no-CApath', '-no-CAstore',
                      '-CAfile', ca, '-certfile', leaf, data=proof)
        if content != receipt_data:
            raise ValueError(f'{role} proof does not authenticate the exact recovery receipt')
    return {'receipt': receipt, 'verified_enrolled_signatures': list(ROLES), 'physical_arm64': 'pending'}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--kit', type=Path, default=Path(__file__).resolve().parent)
    parser.add_argument('--exchange', type=Path, required=True)
    parser.add_argument('--expected-backup-sha256', required=True)
    args = parser.parse_args()
    try:
        print(json.dumps(verify(args.kit, args.exchange, args.expected_backup_sha256), indent=2))
    except (KeyError, OSError, ValueError, subprocess.CalledProcessError) as error:
        parser.exit(2, f'ZunoOS public custody verification failed: {error}\n')
