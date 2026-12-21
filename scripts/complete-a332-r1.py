from pathlib import Path
import time,subprocess,sys
E=Path('evidence/a3.3.2-r1');end=time.monotonic()+1800
while not (E/'image-identity.json').exists():assert time.monotonic()<end;time.sleep(1)
for script in ['accept-a332-r1.py','update-a332-docs-r1.py','report-a332-r1.py','publish-a332-r1.py']:
 subprocess.run([sys.executable,'scripts/'+script],check=True)
print('A332_COMPLETION_SEQUENCE_PASS',flush=True)
