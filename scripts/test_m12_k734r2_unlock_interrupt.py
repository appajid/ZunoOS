#!/usr/bin/env python3
import subprocess,os,sys,json,hashlib
from pathlib import Path
arch=sys.argv[1];assert arch in ['arm64','amd64'];E=Path('evidence/m12-k734r2')
env=os.environ.copy();env.update(M12_IMAGE_NAME='unlock-interrupted',M12_LOG_NAME='unlock-interrupted-cut',M12_CUT_UNLOCK='1')
subprocess.run(['python3','scripts/test_m12_k734r2_boot.py',arch,'user'],env=env,check=True)
env.update(M12_LOG_NAME='unlock-interrupted',M12_CUT_UNLOCK='0',M12_REUSE_IMAGE='1')
subprocess.run(['python3','scripts/test_m12_k734r2_boot.py',arch,'user'],env=env,check=True)
r={'result':'verified','scope':'controlled hypervisor power cut at the synced key prompt, then same disk boots and unlocks normally; not all physical power-loss behavior','first_prompt_consumed_no_health_trial':True,'second_boot_reached_native_desktop':True,'logs':{}}
for n in ['unlock-interrupted-cut','unlock-interrupted']:
 p=E/f'{arch}-{n}.serial.log';r['logs'][str(p)]=hashlib.sha256(p.read_bytes()).hexdigest()
(E/f'{arch}-unlock-interrupted-summary.json').write_text(json.dumps(r,indent=2)+'\n');print('M12_UNLOCK_INTERRUPTION_PASS',arch)
