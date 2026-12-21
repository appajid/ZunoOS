#!/usr/bin/env python3
"""Accept only completed M11 evidence. Missing or failed gates stop publication."""
import json,hashlib,re
from pathlib import Path
E=Path('evidence/m11');refs={}
def load(p):
 p=Path(p);b=p.read_bytes();refs[str(p)]=hashlib.sha256(b).hexdigest();return json.loads(b)
def zero(p):
 p=Path(p);assert p.read_text().strip()=='0',str(p);refs[str(p)]=hashlib.sha256(p.read_bytes()).hexdigest()
queue=load(E/'final-queue-status.json');assert queue.get('active') is None and len(queue['completed'])==6 and all(x['exit']==0 for x in queue['completed'])
elf=load(E/'final-elf-layout.json');assert load(E/'editor-visual-review.json')['result']=='reviewed'
results={}
for a in ['arm64','amd64']:
 native_log=Path(f'evidence/m11/{a}-native-build.log').read_text();assert sum(map(int,re.findall(r'VERIFIED checks=(\d+)',native_log)))==401
 zero(E/f'{a}-native-build.exit');zero(E/f'{a}-panel-test.exit');assert 'M11_WINDOWS_PANEL_VERIFIED checks=36' in (E/f'{a}-panel-test.log').read_text()
 if a=='arm64':zero(E/'arm64-final-rust-build.exit');rust=(E/'arm64-final-rust-build.log').read_text()
 else:zero(E/'amd64-controls-r2-build.exit');zero(E/'amd64-compat-r4-build.exit');rust=(E/'amd64-controls-r2-build.log').read_text()+(E/'amd64-compat-r4-build.log').read_text()
 assert '5 passed; 0 failed' in rust and '4 passed; 0 failed' in rust
 runs=[]
 for n in [6,7]:
  gui=load(E/f'{a}-serial-run{n}.json');ret=load(E/f'{a}-serial-run{n}-retention.json');assert ret and 'M11_PROFILE_REMOVED' in gui['checks']
  zero(E/f'{a}-quiet{n}-state-audit.exit');audit=load(E/f'{a}-quiet{n}-state-audit.json');assert audit['prefix_removed'] and audit['packages_match_new_master'] and audit['saved_bytes']==55
  ram=load(E/f'{a}-quiet{n}-resources.json');assert len(ram['quiet_cpu_windows'])==2 and max(x['cpu_percent'] for x in ram['quiet_cpu_windows'])<=5
  assert max(x['used_mib'] for x in ram['samples'])<=650 and max(x['compat_pss_mib'] for x in ram['samples'])<=256
  assert all(x['compat_processes']==0 for x in ram['samples'][-2:])
  assert any(x['winewayland'] for x in ram['samples'])
  runs.append({'run':n,'gui_checkpoints':len(gui['checks']),'cpu_percent':[x['cpu_percent'] for x in ram['quiet_cpu_windows']],'max_whole_guest_mib':max(x['used_mib'] for x in ram['samples']),'max_compat_pss_mib':max(x['compat_pss_mib'] for x in ram['samples']),'saved_sha256':audit['saved_sha256'],'zero_processes_after_stop_and_remove':True})
 native=load(E/f'final-native-regression/{a}-workflow.json');assert native['boots']==3 and len(native['checks'])==270
 zero(E/f'final-native-regression/{a}-state-audit.exit');assert load(E/f'final-native-regression/{a}-state-audit.json')['result']=='verified'
 resources=load(E/f'final-native-regression/{a}-resource-observations.json');assert resources['delta_mib']<=32 and max(resources['idle_cpu_percent'])<=3 and resources['native_90_file_scan_max_us']<=500000
 assert elf[a]['zuno-settings']['bytes']-Path(f'build/m10.10-final-{a}/zuno-settings').stat().st_size<=16384 and elf[a]['zuno-compat']['bytes']<=524288
 results[a]={'native_assertions':401,'windows_panel_assertions':36,'rust_tests':9,'native_boots':3,'native_gui_checkpoints':270,'native_resources':resources,'editor_runs':runs,'own_elf':elf[a]}
translation=load(E/'translation-r2-observations.json');assert translation['cli_digest_match'];zero(E/'translation-full-state-audit.exit');load(E/'translation-full-state-audit.json');load(E/'translation-r2-retention.json');load(E/'translation-thin-rejection.json');interpretation=load(E/'translation-qualification.json');assert interpretation['evaluation_complete'] and not interpretation['shipped_in_default_profile']
zero(E/'artifact-readback.exit');assert len(load(E/'artifact-readback.json'))>=10;zero(E/'compiler-container-check.exit');assert load(E/'compiler-loop-final-restored.json')['result']=='restored';assert load(E/'compiler-shutdown.json')['root_remounted_read_only']
source=load(E/'production-inputs.json')
for p,h in source.items():assert hashlib.sha256(Path(p).read_bytes()).hexdigest()==h,p
record={'status':'M11 bounded desktop compatibility milestone verified in x86-64 and ARM64 QEMU','date':'2026-11-15','results':results,'translation':interpretation,'physical_arm64':'pending','physical_m11_thinkpad_tests':'not performed','usb':'unchanged','production_os_release':False,'historical_128_mib_wine_goal':'open on x86-64; distinct from declared M11 256 MiB PSS acceptance budget','report':'docs/M11-results.txt','evidence_sha256':refs}
(E/'verified-results.json').write_text(json.dumps(record,indent=2)+'\n');print('M11_ALL_DECLARED_ACCEPTANCE_GATES_PASS')
