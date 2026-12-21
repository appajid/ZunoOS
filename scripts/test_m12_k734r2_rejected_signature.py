#!/usr/bin/env python3
from pathlib import Path
import os,subprocess,hashlib,json,time
E=Path('evidence/m12-k734r2')
while True:
 p=E/'qemu-queue-status.json'
 if p.exists():
  q=json.loads(p.read_text());assert all(x['exit']==0 for x in q['completed'])
  if q['active'] is None and len(q['completed'])==16:break
 time.sleep(2)
for a in ['arm64','amd64']:
 D=Path(f'build/m12-k734r2-{a}');d=D/'bundles-badsig';d.mkdir(exist_ok=False)
 source=D/'bundles/v2.raucb';p=d/'v2.raucb';subprocess.run(['cp','-c',str(source),str(p)],check=True)
 # RAUC appends its CMS signature followed by an eight-byte length. Corrupt
 # the final signature byte, leaving payload and length untouched.
 with p.open('r+b') as f:
  f.seek(-8,2);length=int.from_bytes(f.read(8),'big');assert 128<length<1024*1024
  f.seek(-9,2);old=f.read(1);f.seek(-9,2);f.write(bytes([old[0]^1]))
 p.chmod(0o444)
 def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
 (E/f'{a}-modified-signature-input.json').write_text(json.dumps({'source_sha256':sha(source),'modified_sha256':sha(p),'signature_bytes':length,'mutation':'last CMS byte; payload and appended length unchanged'},indent=2)+'\n')
 env=dict(os.environ,M12_REJECT_SIGNATURE='1',M12_IMAGE_NAME='signature-rejected',M12_LOG_NAME='signature-rejected')
 with (E/f'{a}-signature-rejected.runner.log').open('xb') as log:
  subprocess.run(['python3','scripts/test_m12_k734r2_boot.py',a,'update'],env=env,stdout=log,stderr=log,check=True)
 print('M12_SIGNATURE_REJECTION_PASS',a,flush=True)
(E/'signature-rejection-queue.exit').write_text('0\n')
