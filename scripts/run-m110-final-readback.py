#!/usr/bin/env python3
import subprocess,time
from pathlib import Path
E=Path('evidence/m10-release');end=time.monotonic()+7200
while not (E/'independent-final-audits-v3.exit').exists():assert time.monotonic()<end;time.sleep(2)
assert (E/'independent-final-audits-v3.exit').read_text().strip()=='0'
with (E/'storage-final.log').open('x') as f:subprocess.run(['python3','scripts/start-storage-builder.py','--check-storage'],stdout=f,stderr=f,check=True)
with (E/'artifact-readback.log').open('x') as f:subprocess.run(['python3','-u','scripts/hash-m110-final-artifacts.py'],stdout=f,stderr=f,check=True)
(E/'artifact-readback.exit').write_text('0\n');print('M110_FINAL_READBACK_PASS',flush=True)
