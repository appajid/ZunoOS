#!/usr/bin/env python3
from pathlib import Path
import hashlib,json,sys
E=Path('evidence/m13-r7');prepared=json.loads((E/'prepared-readback.json').read_text());assert prepared['result']=='verified';rows=prepared['files']
for name,v in rows.items():
 p=Path(name);assert p.stat().st_size==v['bytes'] and p.stat().st_mode&0o222==0
def sha(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for b in iter(lambda:f.read(8*1024**2),b''):h.update(b)
 return h.hexdigest()
for a in ['arm64','amd64']:
 assert (E/f'{a}-audit.exit').read_text().strip()=='0'
 d=Path(f'build/m13-r7-{a}').resolve()
 for p in sorted(d.rglob('*')):
  if p.is_file() and str(p) not in rows:
   first=sha(p);second=sha(p);assert first==second
   rows[str(p)]={'bytes':p.stat().st_size,'sha256':first}
   p.chmod(0o555 if p.name in ['agent.sh','m13-probe'] else 0o444)
for a in ['arm64','amd64']:
 for p in sorted(Path(f'build/m13-gpu-r2-{a}').resolve().iterdir()):
  if p.is_file():
   h=sha(p);assert h==sha(p);rows[str(p)]={'bytes':p.stat().st_size,'sha256':h};p.chmod(0o444)
(E/'artifact-readback.json').write_text(json.dumps({'result':'verified','two_complete_reads':True,'files':rows},indent=2)+'\n')
print('M13_ARTIFACT_READBACK_PASS',len(rows))
