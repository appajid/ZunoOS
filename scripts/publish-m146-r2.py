from pathlib import Path
import json,hashlib,tarfile,re,shutil
root=Path('.').resolve();E=root/'evidence/m14.6-r2';r=json.loads((E/'verified-results.json').read_text());assert r['status']=='M14.6 bounded desktop bus policy verified'
out=Path('/Volumes/Macintosh HD2/ZunoOS/releases/M14.6');out.mkdir(exist_ok=False)
manifest={};files=[]
for p in sorted(root.rglob('*')):
 rel=p.relative_to(root)
 if p.is_symlink() or not p.is_file() or any(x in ['build','cache','.git','target','__pycache__'] for x in rel.parts):continue
 if p.name=='.DS_Store' or '.local.' in p.name:continue
 if rel.parts[0]=='evidence' and (len(rel.parts)<2 or not rel.parts[1].startswith('m14.6')):continue
 b=p.read_bytes();assert not re.search(rb'-----BEGIN (?:[A-Z0-9]+ )?PRIVATE KEY-----',b),rel
 manifest[str(rel)]={'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()};files.append((p,str(rel)))
archive=out/'ZunoOS_M14_6_Source_and_Verified_Evidence.tar.gz'
with tarfile.open(archive,'w:gz') as tf:
 for p,rel in files:tf.add(p,arcname=rel,recursive=False)
seen=set()
with tarfile.open(archive,'r:gz') as tf:
 for m in tf:
  assert m.isfile() and m.name in manifest;b=tf.extractfile(m).read();assert len(b)==manifest[m.name]['bytes'] and hashlib.sha256(b).hexdigest()==manifest[m.name]['sha256'];seen.add(m.name)
assert seen==set(manifest)
(out/'SOURCE_MANIFEST.json').write_text(json.dumps(manifest,indent=2)+'\n')
for n in ['M14.6-results.txt','M14.6-plan.txt','M14.6-reproduction.txt','M14-release-review.txt']:
 shutil.copyfile(root/'docs'/n,out/n)
for n in ['artifact-readback.json','verified-results.json']:shutil.copyfile(E/n,out/n)
p=root/'build/m146-r2-common/zuno-session-bus-policy_0.14.6+qa2_all.deb';shutil.copyfile(p,out/p.name)
refs={}
for milestone in ['M14.1','M14.2','M14.3','M14.4','M14.5']:
 for p in sorted((out.parent/milestone).rglob('*')):
  if p.is_file():refs[str(p)]={'bytes':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()}
(out/'INHERITED_SOURCE_PUBLICATION_REFERENCES.json').write_text(json.dumps(refs,indent=2)+'\n')
checks={}
for p in sorted(out.iterdir()):
 if p.is_file():
  h=hashlib.sha256(p.read_bytes()).hexdigest();assert hashlib.sha256(p.read_bytes()).hexdigest()==h;checks[p.name]=h;p.chmod(0o444)
b=''.join(h+'  '+n+'\n' for n,h in checks.items()).encode();p=out/'SHA256SUMS.txt';p.write_bytes(b);assert p.read_bytes()==b and p.read_bytes()==b;p.chmod(0o444);checks[p.name]=hashlib.sha256(b).hexdigest()
(E/'publication-verification.json').write_text(json.dumps({'result':'verified','path':str(out),'archive_members_read_back':len(seen),'files':checks},indent=2)+'\n');print('M145_PUBLICATION_VERIFIED',len(seen))
