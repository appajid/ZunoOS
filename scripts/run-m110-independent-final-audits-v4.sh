#!/bin/sh
set -eu
until grep -q M110_RENDER_MATRIX_PASS evidence/m10-release/display-render-matrix.log; do sleep 2; done
python3 - <<'PY'
import json,subprocess
from pathlib import Path
rows=json.loads(Path('evidence/m10-ab2/final-matrix-guest-results.json').read_text());assert len(rows)==6
for row in rows:
 a,label,kind=row['arch'],row['label'],row['scenario'];out=Path(f'evidence/m10-ab2/{a}-{label}-independent-audit-cleanup-fixed.log');assert not out.exists()
 auditor='scripts/audit-m10-ab4-result.py' if row.get('fixture_generation')==4 else 'scripts/audit-m10-ab2-result.py'
 with out.open('x') as f:subprocess.run(['python3',auditor,a,label,kind],stdout=f,stderr=f,check=True)
 print('M110_SIGNED_DISK_VERIFIED',a,kind,flush=True)
for a in ['amd64','arm64']:
 for kind in ['double','wide']:
  out=Path(f'evidence/m10-release/{a}-display-render-{kind}-independent-audit-cleanup-fixed.log');assert not out.exists()
  with out.open('x') as f:subprocess.run(['sh','scripts/audit-m110-display-render.sh',a,kind],stdout=f,stderr=f,check=True)
  print('M110_DISPLAY_DISK_VERIFIED',a,kind,flush=True)
PY
printf 'M110_INDEPENDENT_FINAL_AUDITS_PASS\n'
