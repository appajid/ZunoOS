from pathlib import Path
import json,time,sys,subprocess
E=Path('evidence/a3.2-ab-r1');end=time.monotonic()+12000
for a in ['arm64','amd64']:
 while True:
  try:
   if json.loads((E/(a+'-badhealth-runtime.json')).read_text())['result']=='verified':break
  except (OSError,ValueError):pass
  assert time.monotonic()<end;time.sleep(2)
 subprocess.run([sys.executable,'scripts/verify-a32ab-artifacts-r1.py',a],check=True)
subprocess.run([sys.executable,'scripts/audit-a32ab-images-r1.py'],check=True);print('AB_HOST_AUDITS_PASS',flush=True)
