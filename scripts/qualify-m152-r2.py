from pathlib import Path
import subprocess,json,hashlib,time,os
E=Path('evidence/m15.2-r1')
# All native builds complete before starting target guests.
for a in ['arm64','amd64']:
 while not (E/f'{a}-native.exit').exists():time.sleep(3)
 assert (E/f'{a}-native.exit').read_text().strip()=='0'
for a in ['arm64','amd64']:
 while not (E/f'{a}-retry-cases-ready.exit').exists():time.sleep(3)
 assert (E/f'{a}-retry-cases-ready.exit').read_text().strip()=='0'
 with (E/f'{a}-runtime-r2.log').open('x') as f:
  r=subprocess.run(['python3','scripts/test_m152_ordinary_r2.py',a],stdout=f,stderr=f)
  if r.returncode==0:
   r=subprocess.run(['python3','scripts/test_m152_diagnostic_r1.py',a,'user'],env=dict(os.environ,M12_REUSE_IMAGE='1'),stdout=f,stderr=f)
   (E/f'{a}-user-runtime.exit').write_text(str(r.returncode)+'\n')
 (E/f'{a}-runtime-r2.exit').write_text(str(r.returncode)+'\n');assert r.returncode==0,a
print('M152_SIX_RUNTIME_PASS',flush=True)
