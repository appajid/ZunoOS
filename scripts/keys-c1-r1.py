from pathlib import Path
import os,json,secrets,subprocess,hashlib
os.umask(0o077);R=Path.cwd();cfg=json.loads(Path('config/storage.local.json').read_text());P=Path(cfg['workspace'])/'.zuno-custody-private/c1-r1';P.mkdir(mode=0o700);pub=R/'build/c1-public-r1';pub.mkdir();pw=P/'unlock.local';pw.write_bytes(secrets.token_bytes(48).hex().encode()+b'\n');O='/opt/homebrew/opt/openssl@3/bin/openssl'
def ssl(*args):
 p=subprocess.run([O,*map(str,args)],capture_output=True)
 if p.returncode:raise RuntimeError(p.stderr.decode(errors='replace')[-1000:])
 return p.stdout
for domain in ['update','foreign']:
 d=P/domain;d.mkdir();(d/'newcerts').mkdir();(d/'index.txt').write_text('');(d/'serial').write_text('1000\n');(d/'crlnumber').write_text('1000\n')
 ssl('genpkey','-algorithm','RSA','-pkeyopt','rsa_keygen_bits:4096','-aes-256-cbc','-pass','file:'+str(pw),'-out',d/'ca.key.pem')
 ssl('req','-new','-x509','-sha256','-days','3650','-key',d/'ca.key.pem','-passin','file:'+str(pw),'-subj','/CN=ZunoOS C1 ISOLATED TEST '+domain,'-addext','basicConstraints=critical,CA:true,pathlen:0','-addext','keyUsage=critical,keyCertSign,cRLSign','-addext','subjectKeyIdentifier=hash','-addext','authorityKeyIdentifier=keyid:always','-out',d/'ca.pem')
 conf=d/'ca.cnf';conf.write_text(f'''[ca]
default_ca=issuer
[issuer]
dir={d}
database=$dir/index.txt
new_certs_dir=$dir/newcerts
certificate=$dir/ca.pem
private_key=$dir/ca.key.pem
serial=$dir/serial
crlnumber=$dir/crlnumber
default_md=sha256
default_days=365
default_crl_days=30
policy=policy
unique_subject=no
[policy]
commonName=supplied
[good]
basicConstraints=critical,CA:false
keyUsage=critical,digitalSignature
extendedKeyUsage=critical,codeSigning
subjectKeyIdentifier=hash
authorityKeyIdentifier=keyid:always
[badpurpose]
basicConstraints=critical,CA:false
keyUsage=critical,digitalSignature
extendedKeyUsage=critical,serverAuth
subjectKeyIdentifier=hash
authorityKeyIdentifier=keyid:always
''')
 for name in (['new','old','badpurpose','weak'] if domain=='update' else ['foreign']):
  ssl('genpkey','-algorithm','RSA','-pkeyopt','rsa_keygen_bits:'+('2048' if name=='weak' else '4096'),'-aes-256-cbc','-pass','file:'+str(pw),'-out',d/(name+'.key.pem'));ssl('req','-new','-key',d/(name+'.key.pem'),'-passin','file:'+str(pw),'-subj','/CN=C1 ISOLATED TEST '+name,'-out',d/(name+'.csr'));ssl('ca','-batch','-notext','-config',conf,'-passin','file:'+str(pw),'-extensions','badpurpose' if name=='badpurpose' else 'good','-in',d/(name+'.csr'),'-out',d/(name+'.pem'))
 if domain=='update':ssl('ca','-config',conf,'-passin','file:'+str(pw),'-revoke',d/'old.pem','-crl_reason','keyCompromise')
 ssl('ca','-config',conf,'-passin','file:'+str(pw),'-gencrl','-out',d/'crl.pem')
d=P/'update'
for name in ['ca.pem','crl.pem']:(pub/name).write_bytes((d/name).read_bytes())
(pub/'keyring.pem').write_bytes((d/'ca.pem').read_bytes()+(d/'crl.pem').read_bytes())
for a in ['arm64','amd64']:
 D=R/('build/c1-r1-'+a);D.mkdir(exist_ok=True);t=D/'policy';t.mkdir()
 for p in pub.iterdir():
  if p.is_file():(t/p.name).write_bytes(p.read_bytes());(t/p.name).chmod(0o644)
 (D/'rauc.conf').write_text(f'''[system]
compatible=zunoos-c1-{a}-qualification-update
bootloader=grub
grubenv=/boot-state/grub/grubenv
mountprefix=/run/rauc
data-directory=/state/rauc
bundle-formats=verity
min-bundle-version=1.0.0
[keyring]
path=/usr/lib/zunoos/trust/update/keyring.pem
check-purpose=codesign
check-crl=true
allow-partial-chain=false
use-bundle-signing-time=false
[slot.rootfs.0]
device=/dev/disk/by-partlabel/ZUNO_ROOT_A
type=raw
bootname=A
[slot.rootfs.1]
device=/dev/disk/by-partlabel/ZUNO_ROOT_B
type=raw
bootname=B
''')
Path('evidence/c1-r1/test-key-isolation.json').write_text(json.dumps({'qualification_only':True,'new_private_keys_outside_source_HD2_and_builder_exports':True,'encrypted_PKCS8':True,'private_directory_mode':'0700','private_files_mode':'0600','public_root_DER_sha256':hashlib.sha256(ssl('x509','-in',d/'ca.pem','-outform','DER')).hexdigest(),'revoked_test_leaf':'old','production_keys_created':False,'managed_owner_bound':False},indent=2)+'\n')
print('C1_ISOLATED_TEST_KEYS_READY')
