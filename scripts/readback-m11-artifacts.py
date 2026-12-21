#!/usr/bin/env python3
from pathlib import Path
import hashlib,json,os
files=[]
for d in ['m11-final-arm64','m11-quiet-amd64']:
 for p in (Path('build')/d).iterdir():
  if p.is_file() and p.suffix in ['.ext4','.img','.vfat','.qcow2'] or p.is_file() and p.name=='vmlinuz':files.append(p)
files += [Path('build/m11-wine-fix/zuno-wine-arm64-unwind-fix-4k.deb')]
rows=[]
for p in files:
 h=hashlib.sha256()
 with p.open('rb') as f:
  while b:=f.read(4*1024*1024):h.update(b)
 rows.append({'path':str(p.resolve()),'bytes':p.stat().st_size,'sha256':h.hexdigest()})
 print('READBACK',p,flush=True)
Path('evidence/m11/artifact-readback.json').write_text(json.dumps(rows,indent=2)+'\n')
Path('evidence/m11/artifact-readback.exit').write_text('0\n')
