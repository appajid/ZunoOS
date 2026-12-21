from pathlib import Path
import subprocess,os,json,hashlib,shutil,base64,textwrap
os.umask(0o077);E=Path('evidence/a3.3.2-r1');private=Path(json.loads(Path('config/storage.local.json').read_text())['private_root'])/'a332-qualification-r1';assert not private.resolve().is_relative_to(Path.cwd().resolve()),'Private test keys must be outside source';private.mkdir(mode=0o700);assert private.stat().st_mode&0o077==0
public=Path('build/a332-public-r1');public.mkdir();ca={};leaf={}
def run(args,**kw):
 p=subprocess.run([str(x) for x in args],stdout=subprocess.PIPE,stderr=subprocess.PIPE,**kw)
 if p.returncode:raise RuntimeError(str(args[0:3])+': '+p.stderr.decode(errors='replace')[-1200:])
 return p.stdout
def key(p,bits=4096):run(['openssl','genpkey','-algorithm','RSA','-pkeyopt','rsa_keygen_bits:'+str(bits),'-out',p]);p.chmod(0o600)
for domain in ['beta','alpha','dev','rescue','qualification']:
 d=private/domain;d.mkdir();(d/'newcerts').mkdir();(d/'index.txt').write_text('');(d/'serial').write_text('1000\n');(d/'crlnumber').write_text('1000\n');k=d/'ca.key.pem';c=d/'ca.pem';key(k)
 run(['openssl','req','-new','-x509','-sha256','-days','3650','-key',k,'-subj','/CN=ZunoOS QUALIFICATION ONLY '+domain,'-addext','basicConstraints=critical,CA:true,pathlen:0','-addext','keyUsage=critical,keyCertSign,cRLSign','-addext','subjectKeyIdentifier=hash','-addext','authorityKeyIdentifier=keyid:always','-out',c])
 cfg=d/'ca.cnf';cfg.write_text(f'''[ ca ]
default_ca=issuer
[ issuer ]
dir={d.resolve()}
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
[ policy ]
commonName=supplied
[ good ]
basicConstraints=critical,CA:false
keyUsage=critical,digitalSignature
extendedKeyUsage=critical,codeSigning
subjectKeyIdentifier=hash
authorityKeyIdentifier=keyid:always
[ badpurpose ]
basicConstraints=critical,CA:false
keyUsage=critical,digitalSignature
extendedKeyUsage=critical,serverAuth
subjectKeyIdentifier=hash
authorityKeyIdentifier=keyid:always
''');ca[domain]=(d,cfg,c)
for name,domain,ext,bits,dates in [('good','beta','good',4096,None),('badpurpose','beta','badpurpose',4096,None),('weak','beta','good',2048,None),('expired','beta','good',4096,('20240101000000Z','20250101000000Z')),('future','beta','good',4096,('20300101000000Z','20310101000000Z')),('revoked','beta','good',4096,None),('alpha','alpha','good',4096,None),('dev','dev','good',4096,None),('rescue','rescue','good',4096,None),('qualification','qualification','good',4096,None)]:
 d,cfg,c=ca[domain];k=d/(name+'.key.pem');csr=d/(name+'.csr.pem');cert=d/(name+'.pem');key(k,bits);run(['openssl','req','-new','-sha256','-key',k,'-subj','/CN=ZunoOS QUALIFICATION ONLY '+name,'-out',csr]);args=['openssl','ca','-batch','-notext','-config',cfg,'-extensions',ext,'-in',csr,'-out',cert]
 if dates:args+=['-startdate',dates[0],'-enddate',dates[1]]
 run(args);leaf[name]=(k,cert,c)
d,cfg,c=ca['beta'];run(['openssl','ca','-config',cfg,'-revoke',leaf['revoked'][1],'-crl_reason','keyCompromise']);fresh=d/'fresh.crl.pem';stale=d/'stale.crl.pem';run(['openssl','ca','-config',cfg,'-gencrl','-out',fresh]);run(['openssl','ca','-config',cfg,'-gencrl','-crl_lastupdate','20200101000000Z','-crl_nextupdate','20210101000000Z','-out',stale]);der=bytearray(run(['openssl','crl','-in',fresh,'-outform','DER']));der[-1]^=1;invalid='-----BEGIN X509 CRL-----\n'+'\n'.join(textwrap.wrap(base64.b64encode(der).decode(),64))+'\n-----END X509 CRL-----\n'
(public/'beta.ca.pem').write_bytes(c.read_bytes());(public/'fresh.crl.pem').write_bytes(fresh.read_bytes());(public/'stale.crl.pem').write_bytes(stale.read_bytes());(public/'invalid.crl.pem').write_text(invalid)
(public/'fresh-keyring.pem').write_bytes(c.read_bytes()+fresh.read_bytes());(public/'missing-keyring.pem').write_bytes(c.read_bytes());(public/'stale-keyring.pem').write_bytes(c.read_bytes()+stale.read_bytes());(public/'invalid-keyring.pem').write_bytes(c.read_bytes()+invalid.encode())
source=hashlib.sha256(b'ZunoOS qualification source inventory v1\n').hexdigest();(public/'source.sha256').write_text(source+'\n');inventory={}
for a in ['arm64','amd64']:
 d=Path('build/a332-r1-'+a)/'bundles';(d/'indexes').mkdir();(d/'bundles').mkdir();payload=b'ZunoOS qualification payload; never install as an OS\n';ph=hashlib.sha256(payload).hexdigest();cases=[]
 def index(name,who='good',changes=None,raw=None,md='sha256',attached=False,payload_change=None,profile='fresh',expected=0):
  dest=d/'indexes'/name;dest.mkdir();obj={'schema':1,'arch':a,'domain':'beta','role':'update','version':'1.0.0','artifact':'installer-template','name':'payload.bin','sha256':ph,'bytes':len(payload),'source_sha256':source};obj.update(changes or {});data=(raw if raw is not None else json.dumps(obj,separators=(',',':'))).encode();(dest/'index.json').write_bytes(data);(dest/'payload.bin').write_bytes(payload_change if payload_change is not None else payload);k,cert,root=leaf[who]
  args=['openssl','cms','-sign','-binary','-md',md,'-in',dest/'index.json','-signer',cert,'-inkey',k,'-certfile',root,'-outform','DER','-out',dest/'signature.der']
  if attached:args+=['-nodetach']
  run(args);cases.append({'kind':'index','name':name,'profile':profile,'expected':expected})
 index('good');index('newer',changes={'version':'1.1.0'});index('payload-tamper',payload_change=b'changed',expected=2)
 for who in ['alpha','dev','rescue','qualification','badpurpose','weak','expired','future','revoked']:index(who,who=who,expected=2)
 index('sha1',md='sha1',expected=2);index('attached',attached=True,expected=2)
 for n,ch in [('arch',{'arch':'amd64' if a=='arm64' else 'arm64'}),('role',{'role':'rescue'}),('domain',{'domain':'alpha'}),('schema',{'schema':2}),('old',{'version':'0.9.0'}),('traversal',{'name':'../payload.bin'}),('unknown',{'extra':'x'}),('size',{'bytes':9999999999}),('source',{'source_sha256':'0'*64})]:index(n,changes=ch,expected=2)
 good=(d/'indexes/good/index.json').read_text();index('duplicate',raw=good[:-1]+',"role":"update"}',expected=2);index('trailing',raw=good+'{}',expected=2)
 index('index-tamper');p=d/'indexes/index-tamper/index.json';p.write_text(p.read_text().replace('1.0.0','0.9.0'));cases[-1]['expected']=2
 for p in ['stale','missing','invalid']:index('crl-'+p,profile=p,expected=2)
 index('oversize',raw=' '*262145,expected=2)
 with __import__('tempfile').TemporaryDirectory(prefix='a332-bundle-') as t:
  t=Path(t);run(['mount','-t','tmpfs','-o','size=32M','tmpfs',t])
  try:
   content=t/'content';content.mkdir();root=t/'root';root.mkdir();(root/'QUALIFICATION_ONLY').write_text('Not an OS image; verify-only fixture\n');run(['mksquashfs',root,content/'rootfs.squashfs','-noappend','-no-progress','-processors','1'])
   for n,who,compat,ver,hook in [('good','good',a,'1.0.0',False),('newer','good',a,'1.1.0',False),('alpha','alpha',a,'1.0.0',False),('dev','dev',a,'1.0.0',False),('qualification','qualification',a,'1.0.0',False),('rescue','rescue',a,'1.0.0',False),('badpurpose','badpurpose',a,'1.0.0',False),('revoked','revoked',a,'1.0.0',False),('expired','expired',a,'1.0.0',False),('future','future',a,'1.0.0',False),('wrong-arch','good','amd64' if a=='arm64' else 'arm64','1.0.0',False),('old','good',a,'0.9.0',False),('hooks','good',a,'1.0.0',True)]:
    manifest=f'[update]\ncompatible=zunoos-a332-{compat}-beta-update\nversion={ver}\n[bundle]\nformat=verity\n[image.rootfs]\nfilename=rootfs.squashfs\n'
    if hook:manifest+='hooks=post-install\n[hooks]\nfilename=hook.sh\n';(content/'hook.sh').write_text('#!/bin/sh\nexit 0\n');(content/'hook.sh').chmod(0o755)
    elif (content/'hook.sh').exists():(content/'hook.sh').unlink()
    (content/'manifest.raucm').write_text(manifest);k,cert,rootca=leaf[who];out=d/'bundles'/(n+'.raucb');run(['rauc','bundle','--cert='+str(cert),'--key='+str(k),'--intermediate='+str(rootca),content,out]);cases.append({'kind':'bundle','name':n,'expected':0 if n in ['good','newer'] else 2})
   p=d/'bundles/tamper.raucb';b=bytearray((d/'bundles/good.raucb').read_bytes());b[-20]^=1;p.write_bytes(b);cases.append({'kind':'bundle','name':'tamper','expected':2})
  finally:run(['umount',t])
 (d/'cases.json').write_text(json.dumps({'qualification_only':True,'never_install_positive_miniature':True,'cases':cases},indent=2)+'\n');inventory[a]={'cases':len(cases),'files':{str(p.relative_to(d)):hashlib.sha256(p.read_bytes()).hexdigest() for p in d.rglob('*') if p.is_file()}}
for p in public.iterdir():p.chmod(0o444)
for p in private.rglob('*.key.pem'):assert p.stat().st_mode&0o077==0
(E/'fixture-manifest.json').write_text(json.dumps({'result':'isolated test PKI/public fixture generation completed','private_keys_excluded_from_public':True,'qualification_only':True,'public_files':{p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in public.iterdir()},'architectures':inventory},indent=2)+'\n');print('A332_ISOLATED_FIXTURES_READY', {a:r['cases'] for a,r in inventory.items()},flush=True)
