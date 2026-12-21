from pathlib import Path
import sys,time,subprocess
E=Path('evidence/a3.2-cleanup-r1');end=time.monotonic()+9000
for a in ['arm64','amd64']:
 while not (E/(a+'-cold-runtime.json')).exists():
  assert time.monotonic()<end;time.sleep(2)
 subprocess.run([sys.executable,'scripts/verify-a32cleanup-artifacts-r1.py',a],check=True)
subprocess.run([sys.executable,'scripts/audit-a32cleanup-images-r1.py'],check=True)
print('CLEANUP_HOST_AUDITS_PASS',flush=True)
