from pathlib import Path
import json,subprocess,time
E=Path('evidence/m14.7-r5');P=Path('evidence/m14.7-pending-r1')
while not (E/'pending-signature-followup.json').exists():
 for n in ['runtime.exit','audits.exit']:
  p=P/n
  if p.exists():assert p.read_text().strip()=='0',(n,p.read_text())
 time.sleep(3)
assert json.loads((E/'pending-signature-followup.json').read_text())['result']=='verified'
for script,log in [('scripts/verify-m147-r5-adoption.py','adoption-readback.log'),('scripts/readback-m147-r5.py','artifact-readback.log')]:
 with (E/log).open('x') as f:r=subprocess.run(['python3',script],stdout=f,stderr=subprocess.STDOUT)
 assert r.returncode==0,(script,r.returncode)
(E/'host-final-readback.exit').write_text('0\n');print('M147_HOST_FINAL_READBACK_PASS',flush=True)
