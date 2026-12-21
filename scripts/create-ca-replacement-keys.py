"""Create five independent, encrypted test authorities and publish their public policy."""
import json
import os
from pathlib import Path
import secrets
import subprocess


os.umask(0o077)
config = json.loads(Path('config/storage.local.json').read_text())
private = Path(config['workspace']) / '.zuno-custody-private/a33-ca-replacement-r1'
public = Path('build/a33-ca-replacement-r1/public')
openssl = '/opt/homebrew/opt/openssl@3/bin/openssl'
private.mkdir(mode=0o700)
public.mkdir(parents=True)
password = private / 'unlock.local'
password.write_text(secrets.token_hex(48) + '\n')


def ssl(*args):
    return subprocess.run([openssl, *map(str, args)], check=True, capture_output=True).stdout


for role in ('old-update', 'new-update', 'old-rescue', 'new-rescue', 'bootstrap'):
    base = private / role
    base.mkdir()
    (base / 'issued').mkdir()
    (base / 'index').touch()
    for filename in ('serial', 'crlnumber'):
        (base / filename).write_text('1000\n')
    for filename in ('ca.key.pem', 'leaf.key.pem'):
        ssl('genpkey', '-algorithm', 'RSA', '-pkeyopt', 'rsa_keygen_bits:4096',
            '-aes-256-cbc', '-pass', f'file:{password}', '-out', base / filename)
    ssl('req', '-x509', '-new', '-key', base / 'ca.key.pem', '-passin', f'file:{password}',
        '-days', 365, '-sha256', '-subj', f'/CN=ZunoOS CA replacement qualification {role}',
        '-addext', 'basicConstraints=critical,CA:true,pathlen:0',
        '-addext', 'keyUsage=critical,keyCertSign,cRLSign',
        '-addext', 'subjectKeyIdentifier=hash', '-addext', 'authorityKeyIdentifier=keyid:always',
        '-out', base / 'ca.pem')
    policy = base / 'ca.cnf'
    policy.write_text(f'''[ca]
default_ca=issuer
[issuer]
dir={base}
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
[names]
commonName=supplied
[leaf]
basicConstraints=critical,CA:false
keyUsage=critical,digitalSignature
extendedKeyUsage=critical,codeSigning
subjectKeyIdentifier=hash
authorityKeyIdentifier=keyid:always
''')
    ssl('req', '-new', '-key', base / 'leaf.key.pem', '-passin', f'file:{password}',
        '-subj', f'/CN=ZunoOS replacement test signer {role}', '-out', base / 'leaf.csr')
    ssl('ca', '-batch', '-notext', '-config', policy, '-passin', f'file:{password}',
        '-extensions', 'leaf', '-in', base / 'leaf.csr', '-out', base / 'leaf.pem')
    out = public / role
    out.mkdir()
    ca = (base / 'ca.pem').read_bytes()
    (out / 'ca.pem').write_bytes(ca)
    ssl('ca', '-config', policy, '-passin', f'file:{password}', '-gencrl', '-out', out / 'crl.pem')
    (out / 'keyring.pem').write_bytes(ca + (out / 'crl.pem').read_bytes())
    print('CA_REPLACEMENT_ISOLATED_AUTHORITY', role, flush=True)
