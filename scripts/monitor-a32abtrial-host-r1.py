from pathlib import Path
import subprocess,sys,time,json
E=Path('evidence/a3.2-abtrial-r1');end=time.monotonic()+14400
for a in ['arm64','amd64']:
 while not (E/(a+'-resume-state.json')).exists():
  assert time.monotonic()<end;time.sleep(2)
 for script,args in [('verify-a32abtrial-runtime-r1.py',[a]),('verify-a32abtrial-artifacts-r1.py',[a])]:subprocess.run([sys.executable,'scripts/'+script]+args,check=True)
subprocess.run([sys.executable,'scripts/audit-a32abtrial-images-r1.py'],check=True)
print('ABTRIAL_HOST_AUDITS_PASS',flush=True)
