#!/usr/bin/env python3
from pathlib import Path
import subprocess,json,hashlib
E=Path('evidence/m12-k734r2');old=E/'control-readonly-pilot/qemu-queue-status.json';prior=json.loads(old.read_text());assert prior['completed'][-1]=={'stage':'arm64-control','exit':1}
state={'active':None,'completed':prior['completed'][:-1],'rejected_control_attempt_sha256':hashlib.sha256(old.read_bytes()).hexdigest()};status=E/'qemu-queue-status.json';assert not status.exists()
def save():status.write_text(json.dumps(state,indent=2)+'\n')
stages=[('arm64-control',['python3','scripts/test_m12_k734r2_control.py','arm64'])]
a='amd64';assert (E/f'{a}-finish-m12-k734r2-live.exit').read_text().strip()=='0'
stages += [(a+'-installation',['python3','scripts/test_m12_k734r2_install.py',a])]+[(a+'-'+c,['python3','scripts/test_m12_k734r2_boot.py',a,c]) for c in ['user','wrong','recovery','update','badboot']]+[(a+'-unlock-interrupted',['python3','scripts/test_m12_k734r2_unlock_interrupt.py',a]),(a+'-control',['python3','scripts/test_m12_k734r2_control.py',a])]
for name,cmd in stages:
 state['active']=name;save();print('M12_RESUME_START',name,flush=True)
 with (E/(name+'.runner.log')).open('xb') as log:r=subprocess.run(cmd,stdout=log,stderr=log)
 state['completed'].append({'stage':name,'exit':r.returncode});state['active']=None;save();print('M12_RESUME_END',name,r.returncode,flush=True)
 if r.returncode:raise SystemExit(r.returncode)
print('M12_CORRECTED_QUEUE_PASS',flush=True)
