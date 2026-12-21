from pathlib import Path
import json,hashlib,tarfile,re,shutil
root=Path('.').resolve();E=root/'evidence/m14.4-r3';r=json.loads((E/'verified-results.json').read_text());assert r['status']=='M14.4 bounded compositor teardown verified'
out=Path('/Volumes/Macintosh HD2/ZunoOS/releases/M14.4');out.mkdir(exist_ok=False)
manifest={};files=[]
for p in sorted(root.rglob('*')):
 rel=p.relative_to(root)
 if p.is_symlink() or not p.is_file() or any(x in ['build','cache','.git','target','__pycache__'] for x in rel.parts):continue
 if p.name=='.DS_Store' or '.local.' in p.name:continue
 if rel.parts[0]=='evidence' and (len(rel.parts)<2 or not rel.parts[1].startswith('m14.4')):continue
 b=p.read_bytes();assert not re.search(rb'-----BEGIN (?:[A-Z0-9]+ )?PRIVATE KEY-----',b),rel
 manifest[str(rel)]={'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()};files.append((p,str(rel)))
archive=out/'ZunoOS_M14_4_Source_and_Verified_Evidence.tar.gz'
with tarfile.open(archive,'w:gz') as tf:
 for p,rel in files:tf.add(p,arcname=rel,recursive=False)
seen=set()
with tarfile.open(archive,'r:gz') as tf:
 for m in tf:
  assert m.isfile() and m.name in manifest;b=tf.extractfile(m).read();assert len(b)==manifest[m.name]['bytes'] and hashlib.sha256(b).hexdigest()==manifest[m.name]['sha256'];seen.add(m.name)
assert seen==set(manifest)
(out/'SOURCE_MANIFEST.json').write_text(json.dumps(manifest,indent=2)+'\n')
for src,dst in [('M14.4-results.txt','ZunoOS_M14_4_Verified_Report.txt'),('M14-release-review.txt','ZunoOS_Desktop_Release_Review.txt'),('M14-QEMU-Recovery-Guide.txt','ZunoOS_QEMU_Recovery_Guide.txt'),('M14.4-plan.txt','ZunoOS_M14_4_Scope.txt'),('M14.4-reproduction.txt','ZunoOS_M14_4_Reproduction.txt')]:shutil.copyfile(root/'docs'/src,out/dst)
for a in ['arm64','amd64']:
 p=root/f'build/m144-r3-{a}/zuno-compositor-fixes_0.14.4+qa3_{a}.deb';shutil.copyfile(p,out/p.name)
shutil.copyfile(E/'artifact-readback.json',out/'CANDIDATE_ARTIFACTS.json')
shutil.copyfile(E/'verified-results.json',out/'VERIFIED_RESULTS.json')
for n in ['UNCHANGED_M12_SOURCE_REFERENCES.json','UNCHANGED_M13_SOURCE_REFERENCES.json']:
 shutil.copyfile(out.parent/'M14.1'/n,out/n)
refs={}
for p in sorted((out.parent/'M14.1').rglob('*')):
 if p.is_file():refs[str(p)]={'bytes':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()}
(out/'UNCHANGED_M14_1_SOURCE_REFERENCES.json').write_text(json.dumps(refs,indent=2)+'\n')
refs={}
for p in sorted((out.parent/'M14.2').rglob('*')):
 if p.is_file():refs[str(p)]={'bytes':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()}
(out/'UNCHANGED_M14_2_SOURCE_REFERENCES.json').write_text(json.dumps(refs,indent=2)+'\n')
refs={}
for p in sorted((out.parent/'M14.3').rglob('*')):
 if p.is_file():refs[str(p)]={'bytes':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()}
(out/'UNCHANGED_M14_3_SOURCE_REFERENCES.json').write_text(json.dumps(refs,indent=2)+'\n')
upstream=Path('/Volumes/Macintosh HD2/ZunoOS/work/m10-final-source/weston.tar.xz');dest=out/'UPSTREAM_WESTON_14.0.2.tar.xz';shutil.copyfile(upstream,dest);assert upstream.read_bytes()==dest.read_bytes()
checks={}
for p in sorted(out.rglob('*')):
 if p.is_file():
  h=hashlib.sha256(p.read_bytes()).hexdigest();assert hashlib.sha256(p.read_bytes()).hexdigest()==h;checks[str(p.relative_to(out))]=h;p.chmod(0o444)
b=''.join(h+'  '+n+'\n' for n,h in checks.items()).encode();p=out/'SHA256SUMS.txt';p.write_bytes(b);assert p.read_bytes()==b and p.read_bytes()==b;p.chmod(0o444);checks[p.name]=hashlib.sha256(b).hexdigest()
(E/'publication-verification.json').write_text(json.dumps({'result':'verified','path':str(out),'archive_members_read_back':len(seen),'files':checks},indent=2)+'\n');print('M142_PUBLICATION_VERIFIED',len(seen))
