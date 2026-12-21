"""Record only public pins and encryption metadata for the isolated test keys."""
import hashlib
import json
from pathlib import Path


config = json.loads(Path('config/storage.local.json').read_text())
private = Path(config['workspace']) / '.zuno-custody-private/a33-ca-replacement-r1'
public = Path('build/a33-ca-replacement-r1/public')
assert private.stat().st_mode & 0o077 == 0
for path in (Path.cwd(), Path(config['private_root']), Path(config['storage_root'])):
    assert not private.resolve().is_relative_to(path.resolve())
keys = list(private.glob('*/*.key.pem'))
assert len(keys) == 10
for key in keys:
    assert key.stat().st_mode & 0o077 == 0
    with key.open('rb') as input_file:
        assert input_file.readline() == b'-----BEGIN ENCRYPTED PRIVATE KEY-----\n'
roles = {}
for folder in sorted(public.iterdir()):
    ca = (folder / 'ca.pem').read_bytes()
    crl = (folder / 'crl.pem').read_bytes()
    assert (folder / 'keyring.pem').read_bytes() == ca + crl
    roles[folder.name] = {
        'ca_sha256': hashlib.sha256(ca).hexdigest(),
        'crl_sha256': hashlib.sha256(crl).hexdigest(),
        'policy_sha256': hashlib.sha256(ca + crl).hexdigest(),
    }
assert len(roles) == len({role['ca_sha256'] for role in roles.values()}) == 5
path = Path('evidence/a3.3-ca-replacement-r1/public-authorities.json')
path.write_text(json.dumps({'encrypted_keys': len(keys), 'roles': roles}, indent=2) + '\n')
print('CA_REPLACEMENT_AUTHORITY_AUDIT_PASS')
