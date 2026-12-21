from pathlib import Path
import time,hashlib,json
E=Path('evidence/m14.1-r5');rows={}
def check(p):
 p=p.resolve()
 def sha():
  h=hashlib.sha256()
  with p.open('rb') as f:
   while b:=f.read(8*1024**2):h.update(b)
  return h.hexdigest()
 h=sha();assert sha()==h;p.chmod(0o555 if p.stat().st_mode&0o111 else 0o444);rows[str(p)]={'bytes':p.stat().st_size,'sha256':h};print('M14_READBACK',p,flush=True)
 (E/'readback-progress.json').write_text(json.dumps({'result':'in progress','files':rows},indent=2)+'\n')
for a in ['arm64','amd64']:
 D=Path(f'build/m14-r5-{a}');ready=E/f'{a}-ready.exit'
 while not ready.exists():time.sleep(2)
 assert ready.read_text().strip()=='0'
 for p in sorted(D.iterdir()):
  if p.is_file() and p.name not in {x+'.img' for x in ['user','recovery','update','badboot','module-reload','signature-rejected']}:check(p)
 for p in sorted((D/'bundles').iterdir()):check(p)
 check(Path(f'build/m14-r5-stage-{a}/stage.img'))
 for c in ['user','recovery','update','badboot','module-reload','signature-rejected']:
  p=E/f'{a}-{c}-audit.exit'
  while not p.exists():time.sleep(2)
  assert p.read_text().strip()=='0';check(D/(c+'.img'))
 check(D/'bundles-badsig/v2.raucb')
(E/'artifact-readback.json').write_text(json.dumps({'result':'verified','two_complete_reads':True,'files':rows},indent=2)+'\n');print('M14_READBACK_PASS',len(rows))
