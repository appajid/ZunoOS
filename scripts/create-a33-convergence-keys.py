"""Create encrypted laboratory signing keys outside all build shares."""
import json
import os
import secrets
import subprocess
from pathlib import Path


os.umask(0o077)
config = json.loads(Path('config/storage.local.json').read_text())
private = Path(config['workspace']) / '.zuno-custody-private/a33-convergence-r1'
public = Path('build/a33-convergence-r1/public')
private.mkdir(mode=0o700)
public.mkdir(parents=True)
password = private / 'unlock.local'
password.write_text(secrets.token_hex(48) + '\n')
passin = f'file:{password}'
openssl = '/opt/homebrew/opt/openssl@3/bin/openssl'


def ssl(*args):
    return subprocess.run([openssl, *map(str, args)], check=True, capture_output=True).stdout


def key(target):
    ssl('genpkey', '-algorithm', 'RSA', '-pkeyopt', 'rsa_keygen_bits:4096',
        '-aes-256-cbc', '-pass', passin, '-out', target)


for role in ('update', 'rescue'):
    directory = private / role
    directory.mkdir()
    (directory / 'issued').mkdir()
    (directory / 'index').touch()
    (directory / 'serial').write_text('1000\n')
    (directory / 'crlnumber').write_text('1000\n')
    policy = directory / 'ca.cnf'
    policy.write_text(f'''[ca]
default_ca=issuer
[issuer]
dir={directory}
database=$dir/index
new_certs_dir=$dir/issued
certificate=$dir/ca.pem
private_key=$dir/ca.key.pem
serial=$dir/serial
crlnumber=$dir/crlnumber
default_days=90
default_crl_days=30
default_md=sha256
policy=names
unique_subject=no
[names]
commonName=supplied
[leaf]
basicConstraints=critical,CA:false
keyUsage=critical,digitalSignature
extendedKeyUsage=critical,codeSigning
subjectKeyIdentifier=hash
authorityKeyIdentifier=keyid:always
''')
    key(directory / 'ca.key.pem')
    ssl('req', '-x509', '-new', '-key', directory / 'ca.key.pem', '-passin', passin,
        '-days', '365', '-sha256', '-subj', f'/CN=ZunoOS A33 laboratory {role} authority',
        '-addext', 'basicConstraints=critical,CA:true,pathlen:0',
        '-addext', 'keyUsage=critical,keyCertSign,cRLSign',
        '-addext', 'subjectKeyIdentifier=hash', '-addext', 'authorityKeyIdentifier=keyid:always',
        '-out', directory / 'ca.pem')
    for generation in ('old', 'new'):
        keyfile = directory / f'{generation}.key.pem'
        request = directory / f'{generation}.csr'
        key(keyfile)
        ssl('req', '-new', '-key', keyfile, '-passin', passin, '-out', request,
            '-subj', f'/CN=ZunoOS A33 laboratory {role} {generation} signer')
        ssl('ca', '-batch', '-notext', '-config', policy, '-passin', passin,
            '-extensions', 'leaf', '-in', request, '-out', directory / f'{generation}.pem')
    for phase in ('overlap', 'retired'):
        if phase == 'retired':
            ssl('ca', '-config', policy, '-passin', passin,
                '-revoke', directory / 'old.pem', '-crl_reason', 'superseded')
        destination = public / role / phase
        destination.mkdir(parents=True)
        ca = (directory / 'ca.pem').read_bytes()
        (destination / 'ca.pem').write_bytes(ca)
        ssl('ca', '-config', policy, '-passin', passin, '-gencrl', '-out', destination / 'crl.pem')
        (destination / 'keyring.pem').write_bytes(ca + (destination / 'crl.pem').read_bytes())
    print('A33 isolated role generated', role, flush=True)
assert private.stat().st_mode & 0o077 == 0
assert all(p.stat().st_mode & 0o077 == 0 and p.read_bytes().startswith(b'-----BEGIN ENCRYPTED PRIVATE KEY-----')
           for p in private.glob('*/*.key.pem'))
