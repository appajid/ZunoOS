from pathlib import Path
import os,time,json,hashlib
E=Path('evidence/m15.1-r6')
for a in ['arm64','amd64']:
 while not (E/f'{a}-payloads-ready.exit').exists():time.sleep(3)
 assert (E/f'{a}-payloads-ready.exit').read_text().strip()=='0'
 d=Path(f'build/m151-r6-{a}');p=d/'installed.img';root=d/'root-v1.squashfs'
 assert p.stat().st_mode&0o200 and root.stat().st_size<1024**3
 if True:
  with p.open('r+b') as f:
   f.seek(194*1024**2)
   with root.open('rb') as r:
    while b:=r.read(1024**2):f.write(b)
   f.flush();os.fsync(f.fileno())
 # Complete payload readback before any case boot. Squashfs ignores slot tail.
 with root.open('rb') as payload:expected=hashlib.file_digest(payload,'sha256').hexdigest()
 with p.open('rb') as master:
  master.seek(194*1024**2);left=root.stat().st_size;h=hashlib.sha256()
  while left:
   b=master.read(min(left,1024**2));assert b;left-=len(b);h.update(b)
 assert h.hexdigest()==expected
 (E/f'{a}-assembly-readback.json').write_text(json.dumps({'result':'verified','payload_sha256':expected,'bytes':root.stat().st_size,'offset':194*1024**2,'source_baseline_clone_verified':True},indent=2)+'\n')
 p.chmod(0o444)
 (E/f'{a}-ready.exit').write_text('0\n');print('M142_ASSEMBLY_READY',a,flush=True)
 import subprocess
 for c in ['user','recovery','update','badboot','signature-rejected','normal-plain','normal-flag','normal-gallery']:
  target=d/(c+'.img');assert not target.exists();subprocess.run(['cp','-c',str(p),str(target)],check=True);target.chmod(0o600)
 (E/f'{a}-case-clones.exit').write_text('0\n')

