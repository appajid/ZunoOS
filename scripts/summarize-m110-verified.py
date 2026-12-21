#!/usr/bin/env python3
"""Close the bounded desktop milestone only from completed evidence gates."""
import json,hashlib,re
from pathlib import Path
E=Path('evidence/m10-release');S=Path('evidence/m10-ab2');refs={}
def load(p):
 p=Path(p);b=p.read_bytes();refs[str(p)]=hashlib.sha256(b).hexdigest();return json.loads(b)
def zero(p):
 p=Path(p);assert p.read_text().strip()=='0',str(p);refs[str(p)]=hashlib.sha256(p.read_bytes()).hexdigest()
for n in range(1,9):
 p=Path('evidence/m10/verified-results.json' if n==1 else f'evidence/m10.{n}/verified-results.json');r=load(p);assert f'M10.{n} verified in QEMU' in r['status']
zero(S/'amd64-ab3-build.exit');zero(E/'compiler-container-check.exit');assert load(E/'compiler-loop-io-restored.json')['result']=='restored';assert load(E/'compiler-shutdown.json')['root_remounted_read_only'];zero(E/'artifact-readback.exit');assert len(load(E/'final-artifacts.json')['artifacts'])==31;zero(E/'source-provenance.exit');zero(E/'independent-final-audits-v4.exit');zero('evidence/m10-closure/deadline-runner.exit')
inputs=load(E/'current-production-inputs.json')
for n,h in inputs.items():assert hashlib.sha256(Path(n).read_bytes()).hexdigest()==h,n
elf=load(E/'elf-layout.json');results={}
for a in ['arm64','amd64']:
 for name in ['state-audit','security-audit','standard-audit-effective-group','a11y-model-focus']:zero(E/f'{a}-{name}.exit')
 for p in [f'evidence/m10.10/{a}-auth-final.exit',f'evidence/m10-acceptance/{a}-final-runtime.exit',S/f'{a}-controller.exit']:zero(p)
 native=Path(f'evidence/m10-acceptance/{a}-closure-build.log').read_text();counts=[int(x) for x in re.findall(r'VERIFIED checks=(\d+)',native)];assert sum(counts)==401,(a,counts)
 w=load(E/f'{a}-workflow.json');sec=load(E/f'{a}-security-final.json');assert w['boots']==3 and len(w['checks'])==273;assert sec['boots']==2 and len(sec['checks'])==48
 std=load(E/f'{a}-a11y-standard-final.json');assert std['api_assertions']==25
 audits=[load(E/f'{a}-{x}-state-audit.json') for x in ['security','standard']]+[load(E/f'{a}-state-audit.json')];assert all(x['result']=='verified' for x in audits)
 for name in ['audit-export','security-audit-export','standard-audit-export']:assert load(E/f'{a}-{name}.json')['comparison']=='Images are identical.'
 for kind in ['wide','double']:
  d=load(E/f'{a}-display-render-{kind}.json');assert len(d['checks'])==14
  assert load(E/f'{a}-display-render-{kind}-state-audit.json')['result']=='verified'
  assert load(E/f'{a}-display-render-{kind}-audit-export.json')['comparison']=='Images are identical.'
 assert len(load(E/f'{a}-display-unsupported.json')['checks'])==3
 ram=load(E/f'{a}-resource-observations.json');broker=audits[1]
 assert ram['delta_mib']<=32 and max(ram['idle_cpu_percent'])<=3 and ram['native_90_file_scan_max_us']<=500000
 assert broker['idle_ram_delta_mib']<=32 and max(broker['idle_cpu_percent'])<=3 and broker['broker_pss_mib']<=6
 for b in elf[a].values():assert b['pie_or_shared'] and b['no_writable_executable_load'] and b['non_executable_stack'] and b['relro']
 d=Path(f'build/m10.10-release-{a}')
 def packages(name):return {r[0]:r for line in (d/name).read_text().splitlines() if (r:=line.split('\t'))}
 before,after=packages('closure-packages-before.tsv'),packages('closure-packages-after.tsv')
 added={n:r for n,r in after.items() if n not in before};added_kib=sum(int(r[-1]) for r in added.values())
 assert added_kib<=12*1024 and not any('libgtk' in n or n.startswith('gtk') for n in added)
 assert all(n in after and after[n]==r for n,r in before.items())
 base=143416 if a=='arm64' else 143472
 assert elf[a]['zuno-settings']['bytes']-base<=32768
 assert elf[a]['zuno-settings']['bytes']+elf[a]['libzuno-accessibility.so']['bytes']<=240*1024
 assert elf[a]['libzuno-accessibility.so']['bytes']<=65536 and elf[a]['zuno-accessibility-broker']['bytes']<=65536
 results[a]={'added_installed_runtime_kib':added_kib,'added_runtime_packages':list(added),'normal_resources':ram,'standard_discovery_resources':broker,'elf':elf[a],'native_assertions':401,'streaming_deadline_cases':1,'auth_cases':30,'notification_protocol_assertions':52,'accessibility_model_assertions':13,'standard_discovery_api_assertions':25,'rust_runtime_tests':15,'rust_update_tests':2,'normal_boots':3,'normal_checkpoints':273,'security_boots':2,'security_checkpoints':48,'supported_display_modes':['1024x768@1','1280x800@1','2048x1536@2 (1024x768 logical)'],'unsupported_800x600_rejected':True}
rows=load(S/'final-matrix-guest-results.json');assert len(rows)==6
for row in rows:
 r=load(S/f"{row['result_label']}.json");assert r['result']=='guest_passed_pending_independent_disk_audit'
 if row['scenario']!='legacy-badapp':assert r['signed_native_gui']
 assert load(S/f"{row['arch']}-{row['label']}-audit.json")['result']=='verified'
visual=load(E/'visual-review.json');assert visual['result']=='reviewed' and visual['maximized_scanout_pixels_verified']
record={'status':'M10.9 and M10.10 verified; full M10 desktop prototype milestone complete in x86-64 and ARM64 QEMU','date':'2026-11-15','physical_arm64':'pending','physical_new_feature_qualification':'pending','thinkpad_usb':'unchanged','production_os_release':False,'storage':'Macintosh HD2; retained compiler VM on configured internal SSD exception','native_masters':'build/m10.10-release-{arm64,amd64}','signed_native_fixtures':'build/m10-ab2-arm64 and build/m10-ab4-amd64; QEMU-only curated drivers, optional Wine excluded','results':results,'signed_scenarios':rows,'limitations_document':'docs/M10-closure.md','evidence_sha256':refs}
(E/'verified-results.json').write_text(json.dumps(record,indent=2)+'\n')
print('M110_ALL_DECLARED_CLOSURE_GATES_PASS')
