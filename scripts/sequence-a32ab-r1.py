from pathlib import Path
import sys,subprocess,time,json
arch=sys.argv[1];assert arch in ['arm64','amd64'];E=Path('evidence/a3.2-ab-r1');end=time.monotonic()+3600
while not (E/(arch+'-prepared.exit')).exists():assert time.monotonic()<end;time.sleep(1)
assert (E/(arch+'-prepared.exit')).read_text().strip()=='0'
for c in ['control','update','badhealth']:subprocess.run([sys.executable,'scripts/run-a32ab-r1.py',arch,c],check=True)
print('AB_SEQUENCE_PASS',arch,flush=True)
