from pathlib import Path
import json,hashlib
E=Path('evidence/a2.1-r4')
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
r=json.loads(Path('evidence/a2.1-r6/runtime-ready-r9.json').read_text())
assert sha(Path('scripts/run-a21-r9.py'))==r['controller_sha256']
agent=next(x for x in r['files'] if x['source']=='tests/a2/agent-r9.sh')
assert sha(Path(agent['source']))==sha(Path(agent['clone']))==agent['sha256']
files={}
for profile in ['a21-r6-arm64','a21-r9-amd64']:
 d=Path('build')/profile
 for p in sorted(d.rglob('*')):
  if p.is_file() and not p.is_symlink():
   h=sha(p);assert sha(p)==h;files[str(p.resolve())]={'bytes':p.stat().st_size,'sha256':h};p.chmod(0o444)
 print('DOUBLE_READ_FROZEN',profile,flush=True)
old=json.loads(Path('evidence/m15.2-r1/artifact-readback.json').read_text())['files']
masters={}
for a in ['arm64','amd64']:
 p=Path(f'build/m152-r1-{a}/installed.img').resolve();h=sha(p);assert h==old[str(p)]['sha256'];masters[str(p)]=h
 print('ORIGINAL_MASTER_UNCHANGED',a,flush=True)
(E/'artifact-readback.json').write_text(json.dumps({'result':'verified','two_complete_reads':True,'files':files,'accepted_M15_2_masters_unchanged':masters,'controller_r9_verified':True,'diagnostic_agent_r9_verified':True},indent=2)+'\n')
print('A21_ARTIFACT_READBACK_PASS',len(files),flush=True)
