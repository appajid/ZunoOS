#!/usr/bin/env python3
from pathlib import Path
import time,json,subprocess,hashlib
E=Path('evidence/m12-k734r2');deadline=time.monotonic()+7200
while True:
 p=E/'qemu-queue-status.json'
 if p.exists():
  r=json.loads(p.read_text())
  assert not any(x['exit'] for x in r['completed']),'a QEMU stage failed; retain evidence'
  if r['active'] is None and len(r['completed'])==16:break
 assert time.monotonic()<deadline;time.sleep(2)
for a in ['arm64','amd64']:
 for n in ['installed','identity-repeat','user','wrong','recovery','update','badboot','unlock-interrupted']:
  subprocess.run(['python3','scripts/audit-m12-k734r2-gpt.py',a,n],check=True)
 for n in ['independent-audits.exit','header-audits.exit']:
  while not (E/n).exists():assert time.monotonic()<deadline;time.sleep(2)
  assert (E/n).read_text().strip()=='0',n
 subprocess.run(['python3','scripts/record-m12-k734r2-identities.py',a],check=True)
 subprocess.run(['python3','scripts/m12-k734r2-resource-results.py',a],check=True)
keys=[b'M12UserUnlockPassword',b'M12RecoveryFixtureOnly256bits-0123456789abcdef0123456789abcdef',b'M12LoginPassword42']
logs=list(E.glob('*.serial.log'))
for p in logs:
 b=p.read_bytes();assert all(k not in b for k in keys),str(p)
(E/'secret-log-scan.json').write_text(json.dumps({'result':'no literal fixture credentials in runtime logs','files':[str(p) for p in logs]},indent=2)+'\n')
(E/'postprocess.exit').write_text('0\n');print('M12_POSTPROCESS_PASS',flush=True)
