from pathlib import Path
import json,time,subprocess
E=Path('evidence/m14.8-r1')
while True:
 try:
  if json.loads((E/'artifact-readback.json').read_text())['result']=='verified':break
 except (FileNotFoundError,json.JSONDecodeError):pass
 time.sleep(3)
assert (E/'compiler-container-check.exit').read_text().strip()=='0'
for script in ['scripts/accept-m148-r1.py','scripts/report-m148-final.py','scripts/close-m148-final-docs.py','scripts/publish-m148-final.py']:
 print('FINALIZING',script,flush=True);subprocess.run(['python3',script],check=True)
assert json.loads((E/'publication-verification.json').read_text())['result']=='verified'
(E/'finalization.exit').write_text('0\n');print('M148_FINALIZATION_PASS',flush=True)
