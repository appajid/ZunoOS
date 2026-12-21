#!/usr/bin/env python3
import subprocess,time,json
from pathlib import Path
ev=Path('evidence/m10-release');end=time.monotonic()+7200
while not Path('evidence/m10-ab2/final-matrix-guest-results.json').exists():
 assert time.monotonic()<end,'signed matrix did not finish';time.sleep(2)
for arch in ['amd64','arm64']:
 for kind in ['double','wide']:
  name=f'{arch}-display-render-{kind}'
  with (ev/(name+'.runner.log')).open('x') as f:subprocess.run(['python3','scripts/test_m110_release_display_render.py',arch,kind],stdout=f,stderr=f,check=True)
  print('M110_RENDER_PASS',arch,kind,flush=True)
  with (ev/(name+'-export.log')).open('x') as f:subprocess.run(['python3','scripts/export-m110-display-render-audit.py',arch,kind],stdout=f,stderr=f,check=True)
  print('M110_RENDER_EXPORT_PASS',arch,kind,flush=True)
print('M110_RENDER_MATRIX_PASS',flush=True)
