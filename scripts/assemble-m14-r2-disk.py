from pathlib import Path
import sys,hashlib,json
arch=sys.argv[1];D=Path(f'build/m14-r2-{arch}');p=D/'installed.img';root=D/'root-v1.squashfs';assert p.stat().st_mode&0o200
with p.open('r+b') as f:
 f.seek(194*1024**2)
 for _ in range(256):f.write(bytes(4*1024**2))
 f.seek(194*1024**2)
 with root.open('rb') as r:
  while b:=r.read(4*1024**2):f.write(b)
 f.flush()
assert root.stat().st_size<=json.loads(Path(f'build/m12-k734r2-{arch}/payload-image-hashes.json').read_text())['v1']['bytes']+4*1024**2
print('M14_DISK_ASSEMBLED',arch)
