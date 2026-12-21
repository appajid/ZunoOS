#!/usr/bin/env python3
import subprocess,time,json
from pathlib import Path
E=Path('evidence/m10-ab2');B=Path('build/m10-ab3-amd64').resolve();end=time.monotonic()+3600
while not (E/'amd64-ab3-build.exit').exists():assert time.monotonic()<end;time.sleep(2)
assert (E/'amd64-ab3-build.exit').read_text().strip()=='0'
for label,legacy in [('native-valid-preload',False),('legacy-valid-preload',True),('legacy-badapp-preload',True)]:
 source=Path('build/m9-amd64/zunoos-m9-ab.img').resolve() if legacy else B/'zunoos-m9-ab.img';target=B/(label+'.img');assert not target.exists();subprocess.run(['cp','-c',str(source),str(target)],check=True);target.chmod(0o644)
inbox=B/'inbox-badapp';inbox.mkdir();subprocess.run(['cp','-c',str(B/'bundles/badapp.raucb'),str(inbox/'badboot.raucb')],check=True)
(E/'amd64-ab3-clones-ready').write_text('ready\n')
while not (E/'amd64-ab3-cases.exit').exists():assert time.monotonic()<end;time.sleep(2)
assert (E/'amd64-ab3-cases.exit').read_text().strip()=='0'
rows=json.loads((E/'final-matrix-progress.json').read_text());assert len(rows)==3 and all(r['arch']=='arm64' for r in rows)
for r in rows:r['fixture_generation']=2
for label,case,kind in [('native-valid-preload','valid','native-valid'),('legacy-valid-preload','valid','legacy-valid'),('legacy-badapp-preload','failed-boot','legacy-badapp')]:
 result_label='amd64-'+label;log=E/(result_label+'.runner.log');assert not log.exists();cmd=['python3','scripts/test_m10_ab3_rng.py','amd64',case,result_label,'--image',str(B/(label+'.img'))]
 if kind=='legacy-badapp':cmd+=['--bundle-dir',str(inbox)]
 print('M110_PRELOAD_INTEGRATION_BEGIN',kind,flush=True);start=time.monotonic()
 with log.open('x') as f:subprocess.run(cmd,stdout=f,stderr=f,check=True)
 rows.append({'arch':'amd64','scenario':kind,'label':label,'result_label':result_label,'fixture_generation':3,'elapsed_s':time.monotonic()-start});(E/'final-preload-progress.json').write_text(json.dumps(rows,indent=2)+'\n');print('M110_PRELOAD_INTEGRATION_GUEST_PASS',kind,flush=True)
assert not (E/'final-matrix-guest-results.json').exists();(E/'final-matrix-guest-results.json').write_text(json.dumps(rows,indent=2)+'\n');print('M110_INTEGRATION_GUEST_MATRIX_PASS cases=6',flush=True)
