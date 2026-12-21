from pathlib import Path
import json,time,subprocess
E=Path('evidence/m15.1-r6')
while True:
 try:
  r=json.loads((E/'artifact-readback.json').read_text());p=E/'compiler-container-check.exit'
  if r['result']=='verified' and p.exists():assert p.read_text().strip()=='0';break
 except (FileNotFoundError,json.JSONDecodeError):pass
 time.sleep(3)
for script in ['scripts/verify-m151-r6-skins-controller2.py','scripts/accept-m151-r6-controller2.py','scripts/report-m151-r6-final.py','scripts/close-m151-r6-docs.py','scripts/publish-m151-r6-final.py']:
 print('FINALIZING',script,flush=True);subprocess.run(['python3',script],check=True)
assert json.loads((E/'publication-verification.json').read_text())['result']=='verified'
(E/'finalization.exit').write_text('0\n');print('M1410_FINALIZATION_PASS',flush=True)
