from pathlib import Path
import subprocess,sys,time
E=Path('evidence/a3.3.3-r1')
for a in ['arm64','amd64']:
 end=time.monotonic()+3600
 while not (E/(a+'-input-identity.json')).exists():
  assert time.monotonic()<end;time.sleep(1)
 subprocess.run([sys.executable,'scripts/run-a333-r2.py',a,'rotation-r2'],check=True)
 print('A333_QEMU_ARCH_PASS',a,flush=True)
