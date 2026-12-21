#!/usr/bin/env python3
import subprocess,json,time
from pathlib import Path
repo=Path.cwd();ev=repo/'evidence/m10-ab2';rows=[]
first=ev/'arm64-legacy-valid-rng.json';end=time.monotonic()+1200
while not first.exists():
 assert time.monotonic()<end,'first migration did not complete';time.sleep(1)
r=json.loads(first.read_text());assert r['signed_native_gui'] and r['result']=='guest_passed_pending_independent_disk_audit'
rows.append({'arch':'arm64','scenario':'legacy-valid','label':'legacy-valid-rng','result_label':'arm64-legacy-valid-rng'})
for arch,label,case,scenario in [('arm64','legacy-badapp','failed-boot','legacy-badapp'),('arm64','native-valid-buffered','valid','native-valid'),('amd64','legacy-valid-quiet','valid','legacy-valid'),('amd64','legacy-badapp','failed-boot','legacy-badapp'),('amd64','native-valid-buffered','valid','native-valid')]:
 result_label=f'{arch}-{label}';log=ev/f'{result_label}.runner.log';assert not log.exists(),str(log)
 cmd=['python3','scripts/test_m10_ab_rng.py',arch,case,result_label,'--image',str((repo/f'build/m10-ab2-{arch}/{label}.img').resolve())]
 if scenario=='legacy-badapp':cmd+=['--bundle-dir',str((repo/f'build/m10-ab2-{arch}/inbox-badapp').resolve())]
 print('M110_INTEGRATION_BEGIN',arch,scenario,flush=True);start=time.monotonic()
 with log.open('x') as f:subprocess.run(cmd,stdout=f,stderr=f,check=True)
 rows.append({'arch':arch,'scenario':scenario,'label':label,'result_label':result_label,'elapsed_s':time.monotonic()-start})
 (ev/'final-matrix-progress.json').write_text(json.dumps(rows,indent=2)+'\n');print('M110_INTEGRATION_GUEST_PASS',arch,scenario,flush=True)
(ev/'final-matrix-guest-results.json').write_text(json.dumps(rows,indent=2)+'\n');print('M110_INTEGRATION_GUEST_MATRIX_PASS cases=6',flush=True)
