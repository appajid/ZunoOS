from pathlib import Path
import hashlib,json,subprocess,time,os
E=Path('evidence/m14.1-r5')
for a in ['arm64','amd64']:
 flag=E/f'{a}-payloads-ready.exit'
 while not flag.exists():time.sleep(2)
 assert flag.read_text().strip()=='0'
 D=Path(f'build/m14-r5-{a}');p=D/'installed.img';root=D/'root-v1.squashfs';n=root.stat().st_size;old=json.loads(Path(f'build/m12-k734r2-{a}/payload-image-hashes.json').read_text())['v1']['bytes'];assert n<=old+4*1024**2 and n<1024**3
 with p.open('r+b') as f:
  f.seek(194*1024**2)
  with root.open('rb') as r:
   while b:=r.read(1024**2):f.write(b)
  # The fresh M12 source has zero padding beyond its original payload.
  left=max(0,old-n)
  while left:
   b=bytes(min(left,1024**2));f.write(b);left-=len(b)
  f.flush();os.fsync(f.fileno())
 (E/f'{a}-ready.exit').write_text('0\n');print('M14_R5_HOST_ASSEMBLED',a,flush=True)
