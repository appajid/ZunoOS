from pathlib import Path
import subprocess,json,hashlib,re,sys,os,time
R=Path.cwd();cfg=json.loads(Path('config/storage.local.json').read_text());P=Path(cfg['workspace'])/'.zuno-custody-private/c1-r1';O='/opt/homebrew/opt/openssl@3/bin/openssl';mode=sys.argv[1];E=Path('evidence/c1-r1')
def ssl(*args):
 r=subprocess.run([O,*map(str,args)],capture_output=True)
 if r.returncode:raise RuntimeError(r.stderr.decode(errors='replace')[-1500:])
 return r.stdout
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def content(src,ca):
 with src.open('rb') as f:f.seek(-8,2);n=int.from_bytes(f.read(8),'big');assert 0<n<=65536;f.seek(-8-n,2);sig=f.read(n)
 p=P/'container-signature.der';p.write_bytes(sig);return src.stat().st_size-8-n,ssl('cms','-verify','-binary','-inform','DER','-in',p,'-CAfile',ca,'-purpose','any').decode()
def sign(src,dest,who='new',changes=None,extra='',md='sha256',oldca=None):
 size,text=content(src,oldca or R/'build/c1-public-r1/construction-cert.pem')
 for key,value in (changes or {}).items():text=re.sub(r'(?m)^'+re.escape(key)+r'=.*$',key+'='+value,text)
 text+=extra;input=P/'manifest.raucm';input.write_text(text);out=P/'signature.der';domain='foreign' if who=='foreign' else 'update';d=P/domain
 ssl('cms','-sign','-binary','-nodetach','-md',md,'-in',input,'-signer',d/(who+'.pem'),'-inkey',d/(who+'.key.pem'),'-passin','file:'+str(P/'unlock.local'),'-certfile',d/'ca.pem','-outform','DER','-out',out);sig=out.read_bytes();assert not dest.exists();subprocess.run(['cp','-c',str(src),str(dest)],check=True);dest.chmod(0o600)
 with dest.open('r+b') as f:f.truncate(size);f.seek(size);f.write(sig);f.write(len(sig).to_bytes(8,'big'));f.flush();os.fsync(f.fileno())
 dest.chmod(0o444);return {'bytes':dest.stat().st_size,'sha256':sha(dest),'manifest_sha256':hashlib.sha256(text.encode()).hexdigest(),'signer':who}
if mode=='preflight':
 for a in ['arm64','amd64']:
  src=Path('build/a32abrollback-r2-'+a)/'bundles/v2.raucb';expected=json.loads(Path('evidence/a3.2-abrollback-r2',a+'-payloads.json').read_text())['v2']['bundle_sha256'];assert sha(src)==expected
  d=Path('build/c1-r2-'+a);row=sign(src,d/'preflight-large-only.raucb',changes={'compatible':'zunoos-c1-'+a+'-qualification-update','version':'1.1.0'},oldca=R/'build/m9-keys/trusted.cert.pem');row['verify_only_never_install']=True;(E/(a+'-large-preflight-fixture.json')).write_text(json.dumps(row,indent=2)+'\n')
 print('C1_LARGE_VERIFICATION_FIXTURES_READY')
elif mode=='final':
 for a in ['arm64','amd64']:
  d=Path('build/c1-r2-'+a);end=time.monotonic()+3600
  while not (E/(a+'-roots.json')).exists():assert time.monotonic()<end;time.sleep(1)
  roots=json.loads((E/(a+'-roots.json')).read_text())['roots'];rows={}
  for name,dest in [('qa-b','good.raucb'),('qa-badhealth','badhealth.raucb'),('ordinary-b','ordinary-good.raucb')]:
   src=d/(name+'.construction.raucb');_,text=content(src,R/'build/c1-public-r1/construction-cert.pem');assert 'sha256='+roots[name]['sha256'] in text;rows[dest]=sign(src,d/'bundles'/dest)
  mini=Path('build/a333-r2-'+a)/'bundles/bundles/new.raucb';oldca=Path('build/a333-r2-'+a)/'public-policy/beta.ca.pem';common={'compatible':'zunoos-c1-'+a+'-qualification-update','version':'1.1.0'}
  for name,who,changes,extra in [('positive-mini','new',{},''),('signature-tamper','new',{},''),('revoked','old',{},''),('foreign','foreign',{},''),('badpurpose','badpurpose',{},''),('weak','weak',{},''),('wrong-arch','new',{'compatible':'zunoos-c1-'+('amd64' if a=='arm64' else 'arm64')+'-qualification-update'},''),('old-version','new',{'version':'0.9.0'},''),('hooks','new',{},'\n[hooks]\nfilename=hook.sh\nhooks=install-check\n'),('payload-tamper','new',{},'')]:
   path=d/'bundles'/(name+'.raucb');row=sign(mini,path,who,{**common,**changes},extra,oldca=oldca)
   if name in ['signature-tamper','payload-tamper']:
    path.chmod(0o600)
    with path.open('r+b') as f:
     f.seek(-9 if name=='signature-tamper' else 4096,2 if name=='signature-tamper' else 0);pos=f.tell();b=f.read(1);f.seek(pos);f.write(bytes([b[0]^1]));f.flush();os.fsync(f.fileno())
    path.chmod(0o444);row['sha256']=sha(path)
   row['miniature_verify_only_never_positive_install']=True;rows[name+'.raucb']=row
  (E/(a+'-signed-artifacts.json')).write_text(json.dumps({'result':'host-signed with fresh isolated C1 keys; runtime qualification pending','files':rows,'private_signing_keys_exported':False},indent=2)+'\n');print('C1_SIGNED_ARTIFACTS_READY',a,flush=True)
else:raise SystemExit('invalid mode')
