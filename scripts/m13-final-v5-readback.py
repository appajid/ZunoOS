#!/usr/bin/env python3
from pathlib import Path
import hashlib,json
E=Path('evidence/m13-final');early=json.loads((E/'early-readback.json').read_text());assert early['result']=='verified';rows=early['files'];profiles={'arm64':'m13-r14','amd64':'m13-r16'}
def sha(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for b in iter(lambda:f.read(8*1024**2),b''):h.update(b)
 return h.hexdigest()
for n,v in rows.items():
 p=Path(n);assert p.stat().st_size==v['bytes'] and p.stat().st_mode&0o222==0,n
for a,profile in profiles.items():
 assert Path(f'evidence/{profile}/{a}-audit.exit').read_text().strip()=='0'
 for p in sorted(Path(f'build/{profile}-{a}').resolve().rglob('*')):
  if p.is_file() and str(p) not in rows:
   h=sha(p);assert h==sha(p);rows[str(p)]={'bytes':p.stat().st_size,'sha256':h};p.chmod(0o555 if p.name in ['agent.sh','m13-probe'] else 0o444);print('FINAL_READBACK',p,flush=True)
(E/'artifact-readback.json').write_text(json.dumps({'result':'verified','two_complete_reads':True,'profiles':profiles,'files':rows},indent=2)+'\n');print('M13_FINAL_ARTIFACT_READBACK_PASS',len(rows))
