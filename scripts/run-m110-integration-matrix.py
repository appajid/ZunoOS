#!/usr/bin/env python3
"""Serialize legacy cold boots: the old M9 health helper has an eight-second bound."""
import subprocess,json,hashlib,time
from pathlib import Path
repo=Path.cwd();ev=repo/'evidence/m10-ab2';accepted=[]
assert (ev/'legacy-preparation.exit').read_text().strip()=='0'
assert (ev/'quiet-legacy-preparation.exit').read_text().strip()=='0'
assert (ev/'buffered-native-preparation.exit').read_text().strip()=='0'
for arch in ['arm64','amd64']:
 assert (ev/f'{arch}-payload-disk.exit').read_text().strip()=='0'
 for label,case,scenario in [('legacy-valid-quiet','valid','legacy-valid'),('legacy-badapp','failed-boot','legacy-badapp'),('native-valid-buffered','valid','native-valid')]:
  result_label=f'{arch}-{label}';log=ev/f'{result_label}.runner.log';assert not log.exists()
  cmd=['python3','scripts/test_m10_ab_final.py',arch,case,result_label,'--image',str((repo/f'build/m10-ab2-{arch}/{label}.img').resolve())]
  if scenario=='legacy-badapp':cmd+=['--bundle-dir',str((repo/f'build/m10-ab2-{arch}/inbox-badapp').resolve())]
  print('M110_INTEGRATION_BEGIN',arch,scenario,flush=True);start=time.monotonic()
  with log.open('x') as f:subprocess.run(cmd,stdout=f,stderr=f,check=True)
  accepted.append({'arch':arch,'scenario':scenario,'label':label,'result_label':result_label,'elapsed_s':time.monotonic()-start,'status':'guest passed; independent disk audit pending'})
  (ev/'matrix-progress.json').write_text(json.dumps(accepted,indent=2)+'\n');print('M110_INTEGRATION_GUEST_PASS',arch,scenario,flush=True)
(ev/'matrix-guest-results.json').write_text(json.dumps(accepted,indent=2)+'\n');print('M110_INTEGRATION_GUEST_MATRIX_PASS cases=6',flush=True)
