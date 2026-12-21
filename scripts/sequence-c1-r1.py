from pathlib import Path
import subprocess,time,sys
E=Path('evidence/c1-r1')
for a in ['arm64','amd64']:
 end=time.monotonic()+10800
 while not (E/(a+'-package.json')).exists() or not (E/(a+'-signed-artifacts.json')).exists():assert time.monotonic()<end;time.sleep(1)
 for script,args in [('run-c1-install-r1.py',[a]),('run-c1-normal-r1.py',[a,'normal']),('run-c1-normal-r1.py',[a,'cold'])]:subprocess.run([sys.executable,'scripts/'+script,*args],check=True)
 (E/(a+'-ordinary-tests-complete')).write_text('0\n')
 while not (E/(a+'-QA-prepared.json')).exists():assert time.monotonic()<end;time.sleep(1)
 subprocess.run([sys.executable,'scripts/run-c1-updates-r1.py',a],check=True)
 print('C1_ARCH_SEQUENCE_PASS',a,flush=True)
