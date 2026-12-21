#!/usr/bin/env python3
"""Reverify the public production policy and locate isolated rotation evidence."""
import argparse
import hashlib
import json
from pathlib import Path
import runpy
import subprocess

SCRIPTS = Path(__file__).resolve().parent
GATE = runpy.run_path(str(SCRIPTS/'run-rc2-trust-gate.py'))
RELEASES, ENROLLED, SSL = (GATE[key] for key in ('RELEASES', 'ENROLLED', 'SSL'))
ROLES = ('update', 'rescue', 'bootstrap')


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def chain(role, leaf, *options):
    args = ['verify', '-x509_strict', '-check_ss_sig', '-crl_check',
            '-trusted', ENROLLED/role/'ca.pem', '-CRLfile', ENROLLED/role/'crl.pem',
            *options, ENROLLED/leaf/'leaf.pem']
    return subprocess.run([SSL, *map(str, args)], capture_output=True, text=True)


def review():
    manifest = ENROLLED/'enrollment.txt'
    expected = GATE['AUTH']['ENROLLMENT_SHA']
    assert sha(manifest) == expected
    lines = manifest.read_text().splitlines()
    foreign = []
    deadlines = {}
    for role in ROLES:
        for name in ('ca.pem', 'leaf.pem', 'crl.pem'):
            assert lines.count(f'{sha(ENROLLED/role/name)}  {role}/{name}') == 1
        assert chain(role, role).returncode == 0
        for other in ROLES:
            if other != role:
                assert chain(role, other).returncode != 0
                foreign.append({'policy': role, 'leaf': other})
        stale = GATE['stale_epoch'](role)
        expiry = chain(role, role, '-attime', stale)
        assert expiry.returncode != 0 and 'CRL has expired' in expiry.stderr
        deadlines[role] = stale

    custody = RELEASES/'A3.3-production-backup-verified-r1'
    verifier = runpy.run_path(str(SCRIPTS/'verify-production-custody.py'))['verify']
    result = verifier(custody, custody/'public-evidence',
                      '36018a89d9b36ffd3a77c3b9ec7f4b4ad964f5234ad2063d612e2b252230af9d')
    stored = json.loads((custody/'verification.json').read_bytes())
    assert result['receipt'] == stored['receipt']
    assert result['verified_enrolled_signatures'] == list(ROLES)

    rehearsals = {}
    for case, release in (('convergence', 'A3.3-convergence-r1'), ('ca-replacement', 'A3.3-ca-replacement-r1')):
        archive = RELEASES/release
        (record,) = (archive/'evidence').rglob('verified-results.json')
        references = json.loads((archive/'publication-manifest.json').read_bytes())['files']
        assert sha(record) == references[record.relative_to(archive).as_posix()]
        data = json.loads(record.read_bytes())
        assert set(data['architectures']) == {'amd64', 'arm64'} and data['physical_ARM64'] == 'pending'
        rehearsals[case] = {'archived_record': str(record), 'sha256': sha(record), 'result': data['result']}
    return {
        'enrollment_sha256': expected, 'production_roles': list(ROLES), 'foreign_role_refusals': foreign,
        'stale_crl_probe_epoch_while_leaf_valid': deadlines,
        'public_custody_receipt_sha256': sha(custody/'public-evidence/recovery/recovery-receipt.json'),
        'offline_backup_verified_roles': result['verified_enrolled_signatures'],
        'isolated_rehearsal_evidence': rehearsals, 'physical_arm64': 'pending',
    }


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    result = review()
    with args.output.open('x') as output:
        json.dump(result, output, indent=2)
        output.write('\n')
    print('Production public trust, custody, and isolated rotation evidence verified')
