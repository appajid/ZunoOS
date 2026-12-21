#!/usr/bin/env python3
import json,time,subprocess
from pathlib import Path
E=Path('evidence/m10-ab2');end=time.monotonic()+600
while not (E/'amd64-legacy-repeat-preparation.exit').exists():assert time.monotonic()<end;time.sleep(1)
assert (E/'amd64-legacy-repeat-preparation.exit').read_text().strip()=='0'
rows=json.loads((E/'final-preload-progress.json').read_text());assert len(rows)==5
label='legacy-badapp-repeat';result_label='amd64-'+label;B=Path('build/m10-ab3-amd64').resolve();start=time.monotonic()
with (E/(result_label+'.runner.log')).open('x') as f:subprocess.run(['python3','scripts/test_m10_ab3_rng.py','amd64','failed-boot',result_label,'--image',str(B/(label+'.img')),'--bundle-dir',str(B/'inbox-badapp')],stdout=f,stderr=f,check=True)
rows.append({'arch':'amd64','scenario':'legacy-badapp','label':label,'result_label':result_label,'fixture_generation':3,'elapsed_s':time.monotonic()-start})
assert not (E/'final-matrix-guest-results.json').exists();(E/'final-matrix-guest-results.json').write_text(json.dumps(rows,indent=2)+'\n');print('M110_INTEGRATION_GUEST_MATRIX_PASS cases=6',flush=True)
