from pathlib import Path
import os,json,subprocess,hashlib,secrets,tempfile,tarfile,shutil
os.umask(0o077);R=Path.cwd();E=R/'evidence/a3.3.3-r1';cfg=json.loads((R/'config/storage.local.json').read_text());P=Path(cfg['workspace'])/'.zuno-custody-private/a333-qualification-r1';assert not P.exists();P.mkdir(mode=0o700);pub=R/'build/a333-public-r1';pub.mkdir();O='/opt/homebrew/opt/openssl@3/bin/openssl';pw=P/'unlock.local';pw.write_bytes(secrets.token_bytes(48).hex().encode()+b'\n');pw.chmod(0o600)
def run(args,ok=True):
 p=subprocess.run([str(x) for x in args],capture_output=True)
 if ok and p.returncode:raise RuntimeError('fixture operation failed: '+str(args[:3])+' '+p.stderr.decode(errors='replace')[-800:])
 return p

def ssl(*args):return run([O,*args]).stdout
def key(p):ssl('genpkey','-algorithm','RSA','-pkeyopt','rsa_keygen_bits:4096','-aes-256-cbc','-pass','file:'+str(pw),'-out',p);p.chmod(0o600)
def sha(data):return hashlib.sha256(data).hexdigest()
ca={};leaves={}
for domain in ['update-one','update-two','bootstrap','rescue','backup','wrong-backup']:
 d=P/domain;d.mkdir();(d/'newcerts').mkdir();(d/'index.txt').write_text('');(d/'serial').write_text('1000\n');(d/'crlnumber').write_text('1000\n');k=d/'ca.key.pem';c=d/'ca.pem';key(k)
 ssl('req','-new','-x509','-sha256','-days','3650','-key',k,'-passin','file:'+str(pw),'-subj','/CN=ZunoOS A333 QUALIFICATION ONLY '+domain,'-addext','basicConstraints=critical,CA:true,pathlen:0','-addext','keyUsage=critical,keyCertSign,cRLSign','-addext','subjectKeyIdentifier=hash','-addext','authorityKeyIdentifier=keyid:always','-out',c)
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
[leaf]
basicConstraints=critical,CA:false
keyUsage=critical,digitalSignature
extendedKeyUsage=critical,codeSigning
subjectKeyIdentifier=hash
authorityKeyIdentifier=keyid:always
[recovery]
basicConstraints=critical,CA:false
keyUsage=critical,keyEncipherment
extendedKeyUsage=emailProtection
subjectKeyIdentifier=hash
authorityKeyIdentifier=keyid:always
''');ca[domain]=(d,k,c,conf)
for n,domain in [('old','update-one'),('new','update-one'),('rootnew','update-two'),('authorizer','bootstrap'),('rescue','rescue'),('recovery','backup'),('wrongrecovery','wrong-backup')]:
 d,_,_,conf=ca[domain];k=d/(n+'.key.pem');csr=d/(n+'.csr');c=d/(n+'.pem');key(k);ssl('req','-new','-key',k,'-passin','file:'+str(pw),'-subj','/CN=A333 QUALIFICATION ONLY '+n,'-out',csr);ssl('ca','-batch','-notext','-config',conf,'-passin','file:'+str(pw),'-extensions','recovery' if 'recovery' in n else 'leaf','-in',csr,'-out',c);leaves[n]=(k,c,domain)
for domain,(d,k,c,conf) in ca.items():ssl('ca','-config',conf,'-passin','file:'+str(pw),'-gencrl','-out',d/'fresh.crl.pem')
d,k,c,conf=ca['update-one'];shutil.copyfile(d/'fresh.crl.pem',d/'overlap.crl.pem');ssl('ca','-config',conf,'-passin','file:'+str(pw),'-revoke',leaves['old'][1],'-crl_reason','keyCompromise');ssl('ca','-config',conf,'-passin','file:'+str(pw),'-gencrl','-out',d/'retired.crl.pem')
# Authenticated-encryption backup, private-only; no backup/private material enters HD2.
backup=P/'separate-backup';backup.mkdir();archive=P/'custody.tar'
with tarfile.open(archive,'w') as t:
 for n in ['update-one/ca.key.pem','update-one/new.key.pem','update-one/ca.pem','update-one/new.pem']:t.add(P/n,arcname=n)
blob=backup/'custody.authenveloped.der';ssl('cms','-encrypt','-binary','-aes-256-gcm','-in',archive,'-outform','DER','-out',blob,leaves['recovery'][1]);archive.unlink()
wrong=run([O,'cms','-decrypt','-binary','-inform','DER','-in',blob,'-recip',leaves['wrongrecovery'][1],'-inkey',leaves['wrongrecovery'][0],'-passin','file:'+str(pw),'-out',P/'wrong.out'],False);assert wrong.returncode!=0
bad=P/'tampered-backup.der';b=bytearray(blob.read_bytes());b[-1]^=1;bad.write_bytes(b);tamper=run([O,'cms','-decrypt','-binary','-inform','DER','-in',bad,'-recip',leaves['recovery'][1],'-inkey',leaves['recovery'][0],'-passin','file:'+str(pw),'-out',P/'tamper.out'],False);assert tamper.returncode!=0
wrongpass=P/'wrong-pass.local';wrongpass.write_bytes(secrets.token_bytes(32).hex().encode());w=run([O,'pkey','-in',leaves['new'][0],'-passin','file:'+str(wrongpass),'-pubout'],False);assert w.returncode!=0
restore=P/'restored';restore.mkdir();restoredtar=P/'restored.tar';ssl('cms','-decrypt','-binary','-inform','DER','-in',blob,'-recip',leaves['recovery'][1],'-inkey',leaves['recovery'][0],'-passin','file:'+str(pw),'-out',restoredtar)
with tarfile.open(restoredtar) as t:
 for member in t.getmembers():assert member.isfile() and '..' not in Path(member.name).parts and not Path(member.name).is_absolute()
 t.extractall(restore,filter='data')
restoredtar.unlink()
for n in ['update-one/ca.key.pem','update-one/new.key.pem','update-one/ca.pem','update-one/new.pem']:assert (restore/n).read_bytes()==(P/n).read_bytes();(restore/n).chmod(0o600)
# Restored CA must issue a usable new leaf; restored leaf must sign target-verified content.
rkey=restore/'restored-issued.key.pem';key(rkey);csr=restore/'restored-issued.csr';ssl('req','-new','-key',rkey,'-passin','file:'+str(pw),'-subj','/CN=A333 restored CA issuance','-out',csr)
# Use a fresh private database, never change the original CA database during restore test.
rd=restore/'ca-state';rd.mkdir();(rd/'newcerts').mkdir();(rd/'index.txt').write_text('');(rd/'serial').write_text('9000\n');(rd/'crlnumber').write_text('9000\n');rcfg=rd/'ca.cnf';s=conf.read_text().replace(str(d),str(rd));s=s.replace('certificate=$dir/ca.pem','certificate='+str(restore/'update-one/ca.pem')).replace('private_key=$dir/ca.key.pem','private_key='+str(restore/'update-one/ca.key.pem'));rcfg.write_text(s);issued=restore/'restored-issued.pem';ssl('ca','-batch','-notext','-config',rcfg,'-passin','file:'+str(pw),'-extensions','leaf','-in',csr,'-out',issued);leaves['restored-issued']=(rkey,issued,'update-one');leaves['restored']=(restore/'update-one/new.key.pem',restore/'update-one/new.pem','update-one')
pins={n:sha(ssl('x509','-in',x[2],'-outform','DER')) for n,x in ca.items() if n not in ['backup','wrong-backup']}
plan={'schema':1,'qualification_only':True,'domains':pins,'transition':['overlap old+new','retire old leaf','independently authorize root-two','retire root-one'],'managed_owner':None,'two_person_control':False,'physical_backup_separation':False};planbytes=json.dumps(plan,sort_keys=True,separators=(',',':')).encode();(pub/'ceremony-plan.json').write_bytes(planbytes);source=sha(planbytes)
for a in ['arm64','amd64']:
 D=R/('build/a333-r1-'+a);D.mkdir();share=D/'bundles';(share/'indexes').mkdir(parents=True);(share/'bundles').mkdir();policies=share/'policies';policies.mkdir()
 for name,domain,crl in [('overlap','update-one','overlap'),('retired','update-one','retired'),('root-new','update-two','fresh'),('bootstrap','bootstrap','fresh'),('rescue','rescue','fresh')]:
  dest=policies/name;dest.mkdir();dd,_,cc,_=ca[domain];cr=dd/(crl+'.crl.pem');(dest/'beta.ca.pem').write_bytes(cc.read_bytes());(dest/'fresh.crl.pem').write_bytes(cr.read_bytes());(dest/'fresh-keyring.pem').write_bytes(cc.read_bytes()+cr.read_bytes());(dest/'source.sha256').write_text(source+'\n')
  cfgtext=(R/('build/a332-r1-'+a)/'public-policy/rauc-fresh.conf').read_text();(dest/'rauc-fresh.conf').write_text(cfgtext)
 shutil.copytree(policies/'overlap',D/'public-policy')
 def sign(data,who,out,attached=False):
  k,c,domain=leaves[who];f=P/'sign-input';f.write_bytes(data);args=['cms','-sign','-binary','-md','sha256','-in',f,'-signer',c,'-inkey',k,'-passin','file:'+str(pw),'-certfile',ca[domain][2],'-outform','DER','-out',out]
  if attached:args+=['-nodetach']
  ssl(*args)
 for who in ['old','new','rootnew','restored','restored-issued']:
  dest=share/'indexes'/who;dest.mkdir();payload=b'A333 qualification payload; never install\n';obj={'schema':1,'arch':a,'domain':'beta','role':'update','version':'1.0.0','artifact':'installer-template','name':'payload.bin','sha256':sha(payload),'bytes':len(payload),'source_sha256':source};data=json.dumps(obj,separators=(',',':')).encode();(dest/'index.json').write_bytes(data);(dest/'payload.bin').write_bytes(payload);sign(data,who,dest/'signature.der')
  raw=(R/('build/a332-r1-'+a)/'bundles/bundles/good.raucb').read_bytes();n=int.from_bytes(raw[-8:],'big');cms=P/'extract-cms.der';cms.write_bytes(raw[-8-n:-8]);known=json.loads((E.parent/'a3.3.2-r1/public-fixture-inventory.json').read_text())[a]['files']['bundles/bundles/good.raucb']['sha256'];assert sha(raw)==known;manifest=ssl('cms','-verify','-binary','-CAfile',R/('build/a332-r1-'+a)/'public-policy/beta.ca.pem','-purpose','any','-inform','DER','-in',cms);sig=P/'bundle-sig.der';sign(manifest,who,sig,True);b=sig.read_bytes();(share/'bundles'/(who+'.raucb')).write_bytes(raw[:-8-n]+b+len(b).to_bytes(8,'big'))
 for name,who,role,changes in [('approved','authorizer','bootstrap',{}),('compromised-root','old','bootstrap',{}),('wrong-role','authorizer','update',{}),('wrong-arch','authorizer','bootstrap',{'arch':'amd64' if a=='arm64' else 'arm64'}),('wrong-source','authorizer','bootstrap',{'source_sha256':'0'*64}),('rescue-approved','rescue','rescue',{}),('rescue-update-signer','new','rescue',{})]:
  dest=share/'indexes'/name;dest.mkdir();payload=(policies/'root-new/beta.ca.pem').read_bytes();obj={'schema':1,'arch':a,'domain':'qualification-rotation','role':role,'version':'1.0.0','artifact':'rescue-template' if role=='rescue' else 'trust-policy','name':'payload.bin','sha256':sha(payload),'bytes':len(payload),'source_sha256':source};obj.update(changes);data=json.dumps(obj,separators=(',',':')).encode();(dest/'index.json').write_bytes(data);(dest/'payload.bin').write_bytes(payload);sign(data,who,dest/'signature.der')
 for name in ['tampered','unsigned']:
  dest=share/'indexes'/name;shutil.copytree(share/'indexes/approved',dest)
  if name=='tampered':(dest/'payload.bin').write_bytes(b'untrusted replacement')
  else:(dest/'signature.der').write_bytes(b'not signed')
 for p in share.rglob('*'):
  if p.is_file():assert b'PRIVATE KEY' not in p.read_bytes();p.chmod(0o644)
print('A333_FIXTURES_READY',flush=True)
(E/'custody-rehearsal.json').write_text(json.dumps({'result':'verified isolated host custody/restore rehearsal','encrypted_private_keys':True,'key_algorithm':'RSA4096','key_encryption':'OpenSSL encrypted PKCS8 AES256CBC; local random passphrase file0600','backup':'CMS AuthEnvelopedData AES256GCM to separate RSA recovery identity','wrong_recovery_key_refused':wrong.returncode!=0,'tampered_backup_refused':tamper.returncode!=0,'wrong_unlock_refused':w.returncode!=0,'restored_files_exact':True,'restored_leaf_and_CA_issuance_require_QEMU_verification':True,'public_CA_DER_sha256':pins,'backup_ciphertext_sha256':sha(blob.read_bytes()),'production_keys_created':False,'managed_owner_bound':False,'physical_offline_or_separate_backup_device_tested':False,'two_person_control':False,'private_keys_exported':False},indent=2)+'\n')
