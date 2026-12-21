from pathlib import Path
import subprocess,time,json,sys
E=Path('evidence/a3.2-abcut-r1');end=time.monotonic()+12000
for a in ['arm64','amd64']:
 while True:
  try:
   if json.loads((E/(a+'-resume-state.json')).read_text())['result']=='verified' and json.loads((E/(a+'-journal-audit.json')).read_text())['result']=='verified separate analysis clone journal replay':break
  except (OSError,ValueError):pass
  assert time.monotonic()<end;time.sleep(2)
 subprocess.run([sys.executable,'scripts/verify-a32abcut-artifacts-r1.py',a],check=True)
subprocess.run([sys.executable,'scripts/audit-a32abcut-images-r1.py'],check=True);print('ABCUT_HOST_AUDITS_PASS',flush=True)
