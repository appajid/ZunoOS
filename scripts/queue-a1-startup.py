from pathlib import Path
import time,subprocess,sys
ROOT=Path(__file__).resolve().parents[1]
E=ROOT/'evidence/a1-r2'
# Run only after both runtime sessions and both full stopped-disk readbacks.
while not all((E/f'a1-r2-{a}-readback.json').exists() for a in ['arm64','amd64']):
 for a in ['arm64','amd64']:
  p=E/f'{a}-controller.exit'
  if p.exists() and p.read_text().strip()!='0':raise RuntimeError('baseline failed; do not continue')
 time.sleep(2)
time.sleep(1)
with (E/'startup-recheck-queue.log').open('x') as f:
 r=subprocess.run([sys.executable,'scripts/probe-a1-startup.py'],cwd=ROOT,stdout=f,stderr=f)
(E/'startup-recheck.exit').write_text(str(r.returncode)+'\n')
raise SystemExit(r.returncode)
