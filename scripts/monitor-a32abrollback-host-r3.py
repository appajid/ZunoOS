from pathlib import Path
import subprocess,sys,time,json
E=Path('evidence/a3.2-abrollback-r2');end=time.monotonic()+14400
for a in ['arm64','amd64']:
 while not (E/(a+'-resume-state.json')).exists():
  assert time.monotonic()<end;time.sleep(2)
 for script,args in [('verify-a32abrollback-runtime-r2.py',[a]),('verify-a32abrollback-artifacts-r2.py',[a])]:subprocess.run([sys.executable,'scripts/'+script]+args,check=True)
subprocess.run([sys.executable,'scripts/audit-a32abrollback-images-r2.py'],check=True)
print('ABROLLBACK_HOST_AUDITS_PASS',flush=True)
