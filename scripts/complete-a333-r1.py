from pathlib import Path
import time,subprocess,sys
E=Path('evidence/a3.3.3-r1');end=time.monotonic()+3600
while not all((E/n).exists() for n in ['image-identity.json','compiler-final-clean.json','compiler-container-check.txt','visual-inspection.json']):assert time.monotonic()<end;time.sleep(1)
for script in ['accept-a333-r1.py','update-a333-docs-r1.py','report-a333-r1.py','publish-a333-r1.py']:subprocess.run([sys.executable,'scripts/'+script],check=True)
print('A333_COMPLETION_SEQUENCE_PASS',flush=True)
