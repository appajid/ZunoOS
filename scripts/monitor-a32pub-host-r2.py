from pathlib import Path
import sys,time,subprocess
E=Path('evidence/a3.2-publish-r2');end=time.monotonic()+6000
for a in ['arm64','amd64']:
 while not (E/(a+'-cold-runtime.json')).exists():
  assert time.monotonic()<end;time.sleep(2)
 subprocess.run([sys.executable,'scripts/verify-a32pub-artifacts-r2.py',a],check=True)
subprocess.run([sys.executable,'scripts/audit-a32pub-images-r2.py'],check=True)
print('PUB_HOST_AUDITS_PASS',flush=True)
