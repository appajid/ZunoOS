from pathlib import Path
import time,hashlib,json
E=Path('evidence/m14.1-final');rows=json.loads((E/'R5-completed-readbacks.json').read_text())['files']
def check(p):
 p=p.resolve()
 if str(p) in rows:
  assert p.stat().st_size==rows[str(p)]['bytes'] and p.stat().st_mode&0o222==0;return
 def sha():
  h=hashlib.sha256()
  with p.open('rb') as f:
   while b:=f.read(8*1024**2):h.update(b)
  return h.hexdigest()
 h=sha();assert sha()==h;p.chmod(0o555 if p.stat().st_mode&0o111 else 0o444);rows[str(p)]={'bytes':p.stat().st_size,'sha256':h};print('M14_READBACK',p,flush=True)
 (E/'readback-progress.json').write_text(json.dumps({'result':'in progress','files':rows},indent=2)+'\n')
for a in ['arm64','amd64']:
 profile='m14-r5' if a=='arm64' else 'm14-r6';EP=Path('evidence/m14.1-r5' if a=='arm64' else 'evidence/m14.1-r6');D=Path(f'build/{profile}-{a}');ready=EP/f'{a}-ready.exit'
 while not ready.exists():time.sleep(2)
 assert ready.read_text().strip()=='0'
 for p in sorted(D.iterdir()):
  if p.is_file() and p.name not in {x+'.img' for x in ['user','recovery','update','badboot','module-reload','signature-rejected']}:check(p)
 for p in sorted((D/'bundles').iterdir()):check(p)
 check(Path(f'build/{profile}-stage-{a}/stage.img'))
 for c in ['user','recovery','update','badboot','module-reload','signature-rejected']:
  p=EP/f'{a}-{c}-audit.exit'
  while not p.exists():time.sleep(2)
  assert p.read_text().strip()=='0';check(D/(c+'.img'))
 check(D/'bundles-badsig/v2.raucb')
(E/'artifact-readback.json').write_text(json.dumps({'result':'verified','two_complete_reads':True,'files':rows},indent=2)+'\n');print('M14_READBACK_PASS',len(rows))
