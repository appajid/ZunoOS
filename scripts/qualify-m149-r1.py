from pathlib import Path
import subprocess,time,json,hashlib
E=Path('evidence/m14.9-r1')
while True:
 try:
  assert json.loads((E/'input-clones.json').read_text())['result']=='verified';break
 except (FileNotFoundError,json.JSONDecodeError):time.sleep(3)
inputs={}
for pattern in ['scripts/*m149*','docs/M14.9-plan.txt']:
 for p in Path('.').glob(pattern):
  if p.is_file():inputs[str(p)]=hashlib.sha256(p.read_bytes()).hexdigest()
(E/'runtime-inputs.json').write_text(json.dumps(inputs,indent=2)+'\n')
for a in ['arm64','amd64']:
 while not (E/f'{a}-prepared.exit').exists():time.sleep(3)
 assert (E/f'{a}-prepared.exit').read_text().strip()=='0'
 for flow in ['candidate-first','candidate-cold','candidate-recovery','fallback-first','fallback-cold']:
  with (E/f'{a}-{flow}-runner.log').open('x') as f:r=subprocess.run(['python3','scripts/test_m149_r1.py',a,flow],stdout=f,stderr=subprocess.STDOUT)
  if r.returncode:(E/f'{a}-{flow}-runtime.exit').write_text(str(r.returncode)+'\n');(E/f'{a}-runtime.exit').write_text(str(r.returncode)+'\n')
  assert r.returncode==0,(a,flow,r.returncode)
 (E/f'{a}-runtime.exit').write_text('0\n')
print('M149_ALL_RUNTIME_PASS',flush=True)
