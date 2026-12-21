from pathlib import Path
import time,hashlib,json,subprocess,os
E=Path('evidence/m15.2-r1')
for a in ['arm64','amd64']:
 while not (E/f'{a}-payload-ready.exit').exists():time.sleep(3)
 assert (E/f'{a}-payload-ready.exit').read_text().strip()=='0'
 d=Path(f'build/m152-r1-{a}');root=d/'root-v1.squashfs';p=d/'installed.img'
 with root.open('rb') as f:h=hashlib.file_digest(f,'sha256').hexdigest()
 with p.open('r+b') as f:
  f.seek(194*1024**2)
  with root.open('rb') as r:
   while b:=r.read(1024**2):f.write(b)
  f.flush();os.fsync(f.fileno())
 with p.open('rb') as f:
  f.seek(194*1024**2);left=root.stat().st_size;actual=hashlib.sha256()
  while left:
   b=f.read(min(left,1024**2));assert b;left-=len(b);actual.update(b)
 assert actual.hexdigest()==h;p.chmod(0o444)
 (E/f'{a}-assembly.json').write_text(json.dumps({'result':'verified','root_sha256':h,'bytes':root.stat().st_size,'offset':194*1024**2},indent=2)+'\n')
 for c in ['normal-plain','user']:
  q=d/(c+'.img');assert not q.exists();subprocess.run(['cp','-c',str(p),str(q)],check=True);q.chmod(0o600)
 (E/f'{a}-case-clones.exit').write_text('0\n');print('M152_ASSEMBLY_PASS',a,flush=True)
