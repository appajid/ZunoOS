from pathlib import Path
import subprocess,time,json,os,signal,sys
E=Path('evidence/a3.2-publish-r2');end=time.monotonic()+3600;parent=int(sys.argv[1])
while not (E/'amd64-retry-runtime.json').exists():
 assert time.monotonic()<end;time.sleep(1)
while True:
 rows=subprocess.check_output(['ps','-axo','pid,ppid,command'],text=True).splitlines()[1:];matches=[]
 for row in rows:
  parts=row.strip().split(None,2)
  if len(parts)==3 and int(parts[1])==parent and ' scripts/qualify-a32pub-desktop-r1.py amd64' in parts[2]:matches.append(int(parts[0]))
 if matches:
  assert len(matches)==1;os.kill(matches[0],signal.SIGTERM);break
 assert time.monotonic()<end;time.sleep(.5)
print('STOPPED_IDLE_OLD_PATH_QUALIFIER',flush=True)
with (E/'amd64-desktop-sequence.log').open('x') as out:subprocess.run([sys.executable,'scripts/qualify-a32pub-desktop-r2.py','amd64'],stdout=out,stderr=subprocess.STDOUT,check=True)
print('CORRECTED_AMD64_DESKTOP_SEQUENCE_PASS',flush=True)
