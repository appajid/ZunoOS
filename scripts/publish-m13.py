#!/usr/bin/env python3
from pathlib import Path
import tarfile,json,hashlib,shutil,io,re
root=Path('.').resolve();E=root/'evidence/m13-final';assert (E/'verified-results.json').exists()
out=Path('/Volumes/Macintosh HD2/ZunoOS/releases/M13');out.mkdir(exist_ok=False)
files=[]
for p in sorted(root.rglob('*')):
 rel=p.relative_to(root)
 if any(x in ['.git','build','cache','target','__pycache__'] for x in rel.parts) or p.is_symlink() or not p.is_file():continue
 if p.name=='.DS_Store' or '.local.' in p.name:continue
 if rel.parts[0]=='evidence' and (len(rel.parts)<2 or not rel.parts[1].startswith('m13')):continue
 b=p.read_bytes();assert not re.search(rb'-----BEGIN (?:[A-Z0-9]+ )?PRIVATE KEY-----',b),(rel,'private key')
 files.append((p,str(rel),hashlib.sha256(b).hexdigest()))
manifest={r:{'sha256':h,'bytes':p.stat().st_size} for p,r,h in files};archive=out/'ZunoOS_M13_Source_and_Verified_Evidence.tar.gz'
with tarfile.open(archive,'w:gz') as tf:
 for p,r,h in files:tf.add(p,arcname=r,recursive=False)
seen=set()
with tarfile.open(archive,'r:gz') as tf:
 for member in tf:
  assert member.isfile() and member.name in manifest;seen.add(member.name);b=tf.extractfile(member).read();assert len(b)==manifest[member.name]['bytes'] and hashlib.sha256(b).hexdigest()==manifest[member.name]['sha256']
assert seen==set(manifest)
(out/'SOURCE_MANIFEST.json').write_text(json.dumps(manifest,indent=2)+'\n')
shutil.copyfile(root/'docs/M13-results.txt',out/'ZunoOS_M13_Verified_Report.txt')
shutil.copyfile(root/'docs/M13-reproduction.txt',out/'ZunoOS_M13_Reproduction.txt')
shutil.copyfile(root/'docs/M13-security-ownership.txt',out/'ZunoOS_M13_Security_Ownership.txt')
refs={}
for p in sorted((out.parent/'M12').rglob('*')):
 if p.is_file():
  h=hashlib.sha256()
  with p.open('rb') as f:
   for b in iter(lambda:f.read(8*1024**2),b''):h.update(b)
  refs[str(p)]={'bytes':p.stat().st_size,'sha256':h.hexdigest()}
(out/'UNCHANGED_M12_SOURCE_REFERENCES.json').write_text(json.dumps(refs,indent=2)+'\n')
shutil.copyfile(root/'docs/M13-driver-fix.txt',out/'ZunoOS_M13_Graphics_Fix.txt')
for a in ['arm64','amd64']:
 d=out/'QA-driver-fix'/a;d.mkdir(parents=True)
 for name in ['virtio-gpu.ko','signer-certificate.pem','virtgpu-build-id','virtgpu-s3.patch','virtgpu_kms.c','modinfo.txt','SHA256SUMS']:
  src=root/f'build/m13-gpu-r2-{a}'/name;dst=d/name;shutil.copyfile(src,dst);assert hashlib.sha256(src.read_bytes()).digest()==hashlib.sha256(dst.read_bytes()).digest()
d=out/'QA-driver-fix'/'amd64-lpc';d.mkdir(parents=True)
for name in ['lpc_ich.ko','signer-certificate.pem','lpc-build-id','lpc-qemu-s3.patch','lpc_ich.c','Makefile','modinfo.txt','SHA256SUMS']:
 src=root/'build/m13-lpc-r3-amd64'/name;dst=d/name;shutil.copyfile(src,dst);assert hashlib.sha256(src.read_bytes()).digest()==hashlib.sha256(dst.read_bytes()).digest()
shutil.copyfile(root/'config/hardware/zuno-resume-native.service',out/'ZunoOS_M13_Native_Resume.service')
shutil.copyfile(root/'config/hardware/zuno-journal-budget.conf',out/'ZunoOS_M13_Journal_Budget.conf')
shutil.copyfile(root/'config/hardware/zuno-memory-budget.conf',out/'ZunoOS_M13_Memory_Budget.conf')
(out/'QA-driver-fix'/'SCOPE.txt').write_text('QEMU engineering profile only. External module taint expected. Development signing, synthetic credentials and fixed QA controllers are not a production trust model. LPC PM quirk is guarded by QEMU and bridge ID 0x2918. System-slot package/A-B integration and physical tests remain pending.\n')
checks={}
for p in sorted(out.rglob('*')):
 if not p.is_file():continue
 h=hashlib.sha256(p.read_bytes()).hexdigest();assert h==hashlib.sha256(p.read_bytes()).hexdigest();checks[str(p.relative_to(out))]=h;p.chmod(0o444)
sums=''.join(h+'  '+n+'\n' for n,h in checks.items()).encode();(out/'SHA256SUMS.txt').write_bytes(sums);assert (out/'SHA256SUMS.txt').read_bytes()==sums and (out/'SHA256SUMS.txt').read_bytes()==sums;(out/'SHA256SUMS.txt').chmod(0o444);checks['SHA256SUMS.txt']=hashlib.sha256(sums).hexdigest()
(E/'publication-verification.json').write_text(json.dumps({'result':'verified','archive_members_read_back':len(seen),'published_files':checks,'path':str(out)},indent=2)+'\n')
print('M13_PUBLICATION_VERIFIED',len(seen),out)
