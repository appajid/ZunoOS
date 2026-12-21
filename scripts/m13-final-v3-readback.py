#!/usr/bin/env python3
from pathlib import Path
import hashlib,json
E=Path('evidence/m13-final');rows={};profiles={'arm64':'m13-r7','amd64':'m13-r10'}
def sha(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for b in iter(lambda:f.read(8*1024**2),b''):h.update(b)
 return h.hexdigest()
for a,profile in profiles.items():
 ep=Path('evidence')/profile;assert (ep/f'{a}-audit.exit').read_text().strip()=='0'
 prepared=json.loads((ep/'prepared-readback.json').read_text());assert prepared['result']=='verified' and prepared['two_complete_reads']
 for name,v in prepared['files'].items():
  if f'/{profile}-{a}/' not in name and f'/{profile}-stage-{a}/' not in name and not (a=='amd64' and '/m13-r9-stage-amd64/' in name):continue
  p=Path(name);assert p.stat().st_size==v['bytes'] and p.stat().st_mode&0o222==0;rows[name]=v
 for p in sorted(Path(f'build/{profile}-{a}').resolve().rglob('*')):
  if p.is_file() and str(p) not in rows:
   h=sha(p);assert h==sha(p);rows[str(p)]={'bytes':p.stat().st_size,'sha256':h};p.chmod(0o555 if p.name in ['agent.sh','m13-probe'] else 0o444);print('RUNTIME_READBACK',p,flush=True)
 for p in sorted(Path(f'build/m13-gpu-r2-{a}').resolve().iterdir()):
  if p.is_file():
   h=sha(p);assert h==sha(p);rows[str(p)]={'bytes':p.stat().st_size,'sha256':h};p.chmod(0o444)
(E/'artifact-readback.json').write_text(json.dumps({'result':'verified','two_complete_reads':True,'profiles':profiles,'files':rows},indent=2)+'\n');print('M13_FINAL_ARTIFACT_READBACK_PASS',len(rows))
