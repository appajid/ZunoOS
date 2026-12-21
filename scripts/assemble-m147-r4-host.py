from pathlib import Path
import os,time,json,hashlib
E=Path('evidence/m14.7-r4')
for a in ['arm64','amd64']:
 while not (E/f'{a}-payloads-ready.exit').exists():time.sleep(3)
 assert (E/f'{a}-payloads-ready.exit').read_text().strip()=='0'
 d=Path(f'build/m147-r4-{a}');p=d/'installed.img';root=d/'root-v1.squashfs'
 assert p.stat().st_mode&0o200 and root.stat().st_size<1024**3
 if a=='amd64':
  with p.open('r+b') as f:
   f.seek(194*1024**2)
   with root.open('rb') as r:
    while b:=r.read(1024**2):f.write(b)
   left=1024**3-root.stat().st_size
   while left:
    n=min(left,1024**2);f.write(bytes(n));left-=n
   f.flush();os.fsync(f.fileno())
 p.chmod(0o444)
 (E/f'{a}-ready.exit').write_text('0\n');print('M142_ASSEMBLY_READY',a,flush=True)
 import subprocess
 for c in ['user','recovery','update','badboot','signature-rejected','normal-plain','normal-flag']:
  target=d/(c+'.img');assert not target.exists();subprocess.run(['cp','-c',str(p),str(target)],check=True);target.chmod(0o600)
 (E/f'{a}-case-clones.exit').write_text('0\n')

