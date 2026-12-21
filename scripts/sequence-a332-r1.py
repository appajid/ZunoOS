from pathlib import Path
import subprocess,sys,time
E=Path('evidence/a3.3.2-r1')
for a in ['arm64','amd64']:
 end=time.monotonic()+3600
 while not (E/(a+'-input-identity-r2.json')).exists():
  assert time.monotonic()<end;time.sleep(1)
 subprocess.run([sys.executable,'scripts/run-a332-r2.py',a,'qualified'],check=True)
 print('A332_QEMU_ARCH_PASS',a,flush=True)
