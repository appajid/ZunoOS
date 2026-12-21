#!/usr/bin/env python3
from pathlib import Path
import json,subprocess,time
E=Path('evidence/m12-k734r2');state={'active':None,'completed':[]};status=E/'qemu-queue-status.json';assert not status.exists()
def save():status.write_text(json.dumps(state,indent=2)+'\n')
for a in ['arm64','amd64']:
 prerequisite=E/f'{a}-finish-m12-k734r2-live.exit';end=time.monotonic()+14400
 while not prerequisite.exists():
  if (E/'assembly.exit').exists() and (E/'assembly.exit').read_text().strip()!='0':raise RuntimeError('assembly failed')
  assert time.monotonic()<end;time.sleep(2)
 assert prerequisite.read_text().strip()=='0'
 stages=[('installation',['python3','scripts/test_m12_k734r2_install.py',a])]+[(c,['python3','scripts/test_m12_k734r2_boot.py',a,c]) for c in ['user','wrong','recovery','update','badboot']]+[('unlock-interrupted',['python3','scripts/test_m12_k734r2_unlock_interrupt.py',a]),('control',['python3','scripts/test_m12_k734r2_control.py',a])]
 for n,cmd in stages:
  stage=a+'-'+n;state['active']=stage;save();print('M12_K734_START',stage,flush=True);log=E/(stage+'.runner.log');assert not log.exists()
  with log.open('xb') as f:r=subprocess.run(cmd,stdout=f,stderr=f)
  state['completed'].append({'stage':stage,'exit':r.returncode});state['active']=None;save();print('M12_K734_END',stage,r.returncode,flush=True)
  if r.returncode:raise SystemExit(r.returncode)
print('M12_K734_QEMU_QUEUE_PASS',flush=True)
