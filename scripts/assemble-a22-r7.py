from pathlib import Path
import json,subprocess,hashlib,os,time
E=Path('evidence/a2.2-r7')
for a in ['arm64','amd64']:
 while not (E/f'{a}-payload-ready.exit').exists():time.sleep(2)
 assert (E/f'{a}-payload-ready.exit').read_text().strip()=='0'
 d=Path(f'build/a22-r7-{a}');root=d/'root-v1.squashfs';p=d/'installed.img'
 assert root.stat().st_size < 512*1024**2
 with p.open('r+b') as f:
  f.seek(194*1024**2)
  with root.open('rb') as r:
   while block:=r.read(1024**2):f.write(block)
  f.flush();os.fsync(f.fileno())
 with root.open('rb') as f:h=hashlib.file_digest(f,'sha256').hexdigest()
 with p.open('rb') as f:
  f.seek(194*1024**2);left=root.stat().st_size;actual=hashlib.sha256()
  while left:
   b=f.read(min(left,1024**2));assert b;left-=len(b);actual.update(b)
 assert actual.hexdigest()==h;p.chmod(0o444)
 for name in ['normal','diagnostic']:
  q=d/(name+'.img');assert not q.exists();subprocess.run(['cp','-c',str(p),str(q)],check=True);q.chmod(0o600)
 (E/f'{a}-assembly.json').write_text(json.dumps({'result':'verified','root_sha256':h,'root_bytes':root.stat().st_size,'root_offset':194*1024**2},indent=2)+'\n')
 (E/f'{a}-assembly.exit').write_text('0\n');print('A22_ASSEMBLY_PASS',a,flush=True)
