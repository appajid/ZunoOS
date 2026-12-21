#!/usr/bin/env python3
import subprocess,time,json
from pathlib import Path
E=Path('evidence/m10-ab2');B=Path('build/m10-ab4-amd64').resolve();end=time.monotonic()+3600
while not (E/'amd64-ab4-factory.exit').exists():assert time.monotonic()<end;time.sleep(1)
assert (E/'amd64-ab4-factory.exit').read_text().strip()=='0'
for label,legacy in [('native-valid-explicit',False),('legacy-valid-explicit',True)]:
 source=Path('build/m9-amd64/zunoos-m9-ab.img').resolve() if legacy else B/'zunoos-m9-ab.img';target=B/(label+'.img');assert not target.exists();subprocess.run(['cp','-c',str(source),str(target)],check=True);target.chmod(0o644)
(E/'amd64-ab4-clones-ready').write_text('ready\n')
while not (E/'amd64-ab4-cases.exit').exists():assert time.monotonic()<end;time.sleep(1)
assert (E/'amd64-ab4-cases.exit').read_text().strip()=='0'
first=E/'amd64-legacy-badapp-explicit.json'
while not first.exists():assert time.monotonic()<end;time.sleep(1)
assert json.loads(first.read_text())['result']=='guest_passed_pending_independent_disk_audit'
rows=json.loads((E/'final-matrix-progress.json').read_text());assert len(rows)==3 and all(r['arch']=='arm64' for r in rows)
for r in rows:r['fixture_generation']=2
rows.append({'arch':'amd64','scenario':'legacy-badapp','label':'legacy-badapp-explicit','result_label':'amd64-legacy-badapp-explicit','fixture_generation':4,'bios_explicit_mounts':True})
for label,kind in [('native-valid-explicit','native-valid'),('legacy-valid-explicit','legacy-valid')]:
 result_label='amd64-'+label;log=E/(result_label+'.runner.log');assert not log.exists();print('M110_EXPLICIT_INTEGRATION_BEGIN',kind,flush=True);start=time.monotonic()
 with log.open('x') as f:subprocess.run(['python3','scripts/test_m10_ab4_rng.py','amd64','valid',result_label,'--image',str(B/(label+'.img'))],stdout=f,stderr=f,check=True)
 rows.append({'arch':'amd64','scenario':kind,'label':label,'result_label':result_label,'fixture_generation':4,'bios_explicit_mounts':True,'elapsed_s':time.monotonic()-start});(E/'final-explicit-progress.json').write_text(json.dumps(rows,indent=2)+'\n');print('M110_EXPLICIT_INTEGRATION_GUEST_PASS',kind,flush=True)
assert not (E/'final-matrix-guest-results.json').exists();(E/'final-matrix-guest-results.json').write_text(json.dumps(rows,indent=2)+'\n');print('M110_INTEGRATION_GUEST_MATRIX_PASS cases=6',flush=True)
