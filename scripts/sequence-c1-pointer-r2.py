from pathlib import Path
import time,subprocess,json,sys
E=Path('evidence/c1-r1');end=time.monotonic()+14400
while not (E/'amd64-updates-runtime.json').exists():assert time.monotonic()<end;time.sleep(2)
D=Path('build/c1-r2-amd64');target=D/'pointer-check-r2.img';assert not target.exists()
subprocess.run(['cp','-c',str(D/'normal.img'),str(target)],check=True);target.chmod(0o600)
subprocess.run([sys.executable,'scripts/run-c1-pointer-r2.py','amd64','normal'],check=True)
print('C1_EXPLICIT_POINTER_CHECK_PASS',flush=True)
