#!/usr/bin/env python3
import subprocess,json,time
from pathlib import Path
E=Path('evidence/m12');state={'active':None,'completed':[]};path=E/'qemu-queue-status.json';assert not path.exists()
def save():path.write_text(json.dumps(state,indent=2)+'\n')
for arch in ['arm64','amd64']:
 prerequisite=E/f'{arch}-r13-live.exit';deadline=time.monotonic()+1800
 while not prerequisite.exists():assert time.monotonic()<deadline,'preparation deadline';time.sleep(1)
 assert prerequisite.read_text().strip()=='0',str(prerequisite)
 for stage,cmd in [('installation',['python3','scripts/test_m12_install.py',arch])]+[(c,['python3','scripts/test_m12_boot.py',arch,c]) for c in ['user','wrong','recovery','update','badboot']]+[('control',['python3','scripts/test_m12_control.py',arch])]:
  name=arch+'-'+stage;state['active']=name;save();print('M12_STAGE_START',name,flush=True)
  log=E/(name+'.runner.log');assert not log.exists()
  with log.open('xb') as f:r=subprocess.run(cmd,stdout=f,stderr=f)
  state['completed'].append({'stage':name,'exit':r.returncode});state['active']=None;save();print('M12_STAGE_END',name,r.returncode,flush=True)
  if r.returncode:raise SystemExit(r.returncode)
print('M12_QEMU_QUEUE_PASS',flush=True)
