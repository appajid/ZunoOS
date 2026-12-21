#!/usr/bin/env python3
import subprocess,json,time
from pathlib import Path
E=Path('evidence/m11');assert (E/'amd64-serial-run6-retention.json').is_file();assert (E/'arm64-observer-final-preparation.exit').read_text().strip()=='0';assert (E/'translation-r2-final-preparation.exit').read_text().strip()=='0'
queue=[
 ('arm64-editor6',['python3','scripts/test_m11_quiet_editor.py','arm64','--run','6'],E/'arm64-serial-run6-runner.log'),
 ('arm64-editor7',['python3','scripts/test_m11_quiet_editor.py','arm64','--run','7'],E/'arm64-serial-run7-runner.log'),
 ('amd64-editor7',['python3','scripts/test_m11_quiet_editor.py','amd64','--run','7'],E/'amd64-serial-run7-runner.log'),
 ('arm64-native',['python3','scripts/test_m11_final_native.py','arm64'],E/'final-native-regression/arm64-runner.log'),
 ('amd64-native',['python3','scripts/test_m11_final_native.py','amd64'],E/'final-native-regression/amd64-runner.log'),
 ('translation',['python3','scripts/test_m11_translation_serial.py'],E/'translation-r2-runner.log')]
records=[]
for label,cmd,log in queue:
 assert not log.exists(),str(log)
 (E/'final-queue-status.json').write_text(json.dumps({'active':label,'completed':records},indent=2)+'\n');print('M11_QUEUE_START',label,flush=True);start=time.monotonic()
 with log.open('xb') as f:r=subprocess.run(cmd,stdout=f,stderr=f)
 records.append({'label':label,'command':cmd,'log':str(log),'exit':r.returncode,'wall_seconds':time.monotonic()-start});(E/(label+'-queue.exit')).write_text(str(r.returncode)+'\n')
 if r.returncode:
  (E/'final-queue-status.json').write_text(json.dumps({'failed':label,'completed':records},indent=2)+'\n');raise SystemExit(r.returncode)
 print('M11_QUEUE_PASS',label,flush=True)
(E/'final-queue-status.json').write_text(json.dumps({'active':None,'completed':records},indent=2)+'\n');print('M11_FINAL_QUEUE_FINISHED',flush=True)
