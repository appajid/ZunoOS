"""Independently check leaf identity, chain and explicit revocation on the host."""
import hashlib
import json
import subprocess
from pathlib import Path


config = json.loads(Path('config/storage.local.json').read_text())
private = Path(config['workspace']) / '.zuno-custody-private/a33-convergence-r1'
public = Path('build/a33-convergence-r1/public')
openssl = '/opt/homebrew/opt/openssl@3/bin/openssl'
keys = list(private.glob('*/*.key.pem'))
assert private.stat().st_mode & 0o077 == 0
assert len(keys) == 6
assert all(key.stat().st_mode & 0o077 == 0 and
           key.read_bytes().startswith(b'-----BEGIN ENCRYPTED PRIVATE KEY-----') for key in keys)
rows = {}
for role in ('update', 'rescue'):
    rows[role] = {}
    for phase in ('overlap', 'retired'):
        policy = public / role / phase
        statuses = {}
        for generation in ('old', 'new'):
            leaf = private / role / f'{generation}.pem'
            result = subprocess.run([openssl, 'verify', '-x509_strict', '-purpose', 'any',
                                     '-crl_check_all', '-CAfile', str(policy / 'ca.pem'),
                                     '-CRLfile', str(policy / 'crl.pem'), str(leaf)],
                                    capture_output=True)
            if phase == 'retired' and generation == 'old':
                assert result.returncode != 0 and b'error 23' in result.stderr
                assert b'certificate revoked' in result.stderr
                statuses[generation] = 'certificate revoked'
            else:
                assert result.returncode == 0
                statuses[generation] = 'verified'
        rows[role][phase] = {
            'leaf_status': statuses,
            'ca_sha256': hashlib.sha256((policy / 'ca.pem').read_bytes()).hexdigest(),
            'crl_sha256': hashlib.sha256((policy / 'crl.pem').read_bytes()).hexdigest(),
        }
assert rows['update']['overlap']['ca_sha256'] != rows['rescue']['overlap']['ca_sha256']
output = Path('evidence/a3.3-convergence-r1/key-policy-audit.json')
output.write_text(json.dumps({'encrypted_private_keys': len(keys), 'roles': rows}, indent=2) + '\n')
print('A33_HOST_REVOCATION_AUDIT_PASS')
