from pathlib import Path
import hashlib,json,subprocess
E=Path('evidence/a2.2-r2');ready=json.loads((E/'runtime-ready-r7.json').read_text());assert ready['result']=='verified'
assert hashlib.sha256(Path('scripts/run-a22-r2.py').read_bytes()).hexdigest()==ready['controller_sha256']
for a in ['arm64','amd64']:
 for mode in ['normal','cold','diagnostic']:
  tag=a+'-'+mode
  with (E/(tag+'-run.log')).open('x') as f:r=subprocess.run(['python3','scripts/run-a22-r2.py',a,mode],stdout=f,stderr=f)
  (E/(tag+'.exit')).write_text(str(r.returncode)+'\n');assert r.returncode==0,tag
  print('A22_CASE_COMPLETED',tag,flush=True)
(E/'runtime-queue.exit').write_text('0\n');print('A22_ALL_SIX_RUNS_PASS',flush=True)
