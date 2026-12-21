from pathlib import Path
import hashlib,json,time
E=Path('evidence/m14.7-r5');rows={}
while not (E/'all-audits.exit').exists():time.sleep(5)
assert (E/'all-audits.exit').read_text().strip()=='0'
assert json.loads((E/'pending-signature-followup.json').read_text())['result']=='verified'
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def check(p):
 h=sha(p);assert sha(p)==h;p.chmod(0o555 if p.stat().st_mode&0o111 else 0o444)
 rows[str(p.resolve())]={'bytes':p.stat().st_size,'sha256':h}
 (E/'readback-progress.json').write_text(json.dumps({'result':'in progress','files':rows},indent=2)+'\n');print('M142_READBACK',p,flush=True)
for a in ['arm64','amd64']:
 d=Path(f'build/m147-r5-{a}')
 for p in sorted(d.iterdir()):
  if p.is_file():check(p)
 for sub in ['bundles','bundles-badsig','bundles-badboot-as-v2','tools','tools-pending']:
  if not (d/sub).exists():continue
  for p in sorted((d/sub).iterdir()):
   if p.is_file():check(p)
 check(Path(f'build/m147-r5-stage-{a}/stage.img'))
(E/'artifact-readback.json').write_text(json.dumps({'result':'verified','two_complete_reads':True,'files':rows},indent=2)+'\n');print('M142_READBACK_PASS',len(rows),flush=True)
