from pathlib import Path
import hashlib,json,time
E=Path('evidence/m14.9-r1')
while not (E/'all-audits.exit').exists():time.sleep(3)
assert (E/'all-audits.exit').read_text().strip()=='0';rows={}
for a in ['arm64','amd64']:
 for c in ['candidate','fallback']:
  p=Path(f'build/m149-r1-{a}/{c}.img')
  def sha():
   with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
  h=sha();assert sha()==h;p.chmod(0o444);rows[str(p.resolve())]={'bytes':p.stat().st_size,'sha256':h}
  (E/'readback-progress.json').write_text(json.dumps({'result':'in progress','files':rows},indent=2)+'\n');print('M149_READBACK',a,c,flush=True)
(E/'artifact-readback.json').write_text(json.dumps({'result':'verified','two_complete_reads':True,'files':rows},indent=2)+'\n');print('M149_ARTIFACT_READBACK_PASS',flush=True)
