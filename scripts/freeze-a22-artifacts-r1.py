from pathlib import Path
import json,stat,hashlib
E=Path('evidence/a2.2-r10');core=json.loads((E/'core-verification.json').read_text());assert core['result']=='verified bounded core';rows={}
for a in ['arm64','amd64']:
 d=Path('build/a22-r8-'+a);files={}
 for name in ['installed.img','normal.img','diagnostic-r3.img','root-v1.squashfs','initrd.img','observer-initrd.img','desktop-shell.so','keyboard.so']:
  p=d/name;assert p.is_file();p.chmod(0o444);r={'path':str(p.resolve()),'bytes':p.stat().st_size,'mode':stat.S_IMODE(p.stat().st_mode)}
  if name=='installed.img':r.update(sha256=core['profiles'][a]['master']['sha256'],scope='complete stable full-file read')
  elif name in ['normal.img','diagnostic-r3.img']:r.update(root_payload_sha256=core['profiles'][a]['root_sha256'],state_audit_sha256=hashlib.sha256((E/(a+'-'+name.removesuffix('.img')+'-state-audit.json')).read_bytes()).hexdigest(),scope='complete Root A readback plus stopped state/GPT/LUKS audit; not full raw-case hashing')
  else:
   with p.open('rb') as f:r['sha256']=hashlib.file_digest(f,'sha256').hexdigest()
  files[name]=r
 for p in Path('build/a22-native-r12-'+a).iterdir():p.chmod(p.stat().st_mode&0o777&~0o222);assert hashlib.sha256(p.read_bytes()).hexdigest()==core['profiles'][a]['native'][p.name]['sha256']
 rows[a]=files
(E/'artifact-freeze.json').write_text(json.dumps({'result':'verified and read-only','artifacts':rows,'policy':'never run/write the accepted masters or cases directly; clone to a new identity'},indent=2)+'\n');print('A22_ARTIFACTS_FROZEN')
