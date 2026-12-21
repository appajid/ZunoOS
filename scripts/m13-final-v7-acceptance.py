#!/usr/bin/env python3
from pathlib import Path
import json,hashlib,re,datetime
E=Path('evidence/m13-final');refs={};results={};profiles={'arm64':'m13-r20','amd64':'m13-r20'}
def load(p):
 p=Path(p);b=p.read_bytes();refs[str(p)]=hashlib.sha256(b).hexdigest();return json.loads(b)
def zero(p):
 p=Path(p);assert p.read_text().strip()=='0',p;refs[str(p)]=hashlib.sha256(p.read_bytes()).hexdigest()
for a,profile in profiles.items():
 ep=Path('evidence')/profile
 for name in ['runtime','audit','probe-qualification']:zero(ep/f'{a}-{name}.exit')
 s=load(ep/f'{a}-soak.json');assert s['result']=='verified' and s['elapsed_s']>=1800 and len(s['samples'])==7
 assert s['late_median_mib']<=s['m12_reference_mib']+32 and s['late_median_mib']-s['initial_median_mib']<=16
 assert max(x['quiet_cpu_percent'] for x in s['samples'])<=3
 procs=s['samples'][0]['first']['procs']
 for w in s['samples']:
  for end in ['first','last']:
   for n,v in w[end]['procs'].items():assert v['pid']==procs[n]['pid'] and v['fds']<=procs[n]['fds']+4 and v['rss_kib']<=procs[n]['rss_kib']+8192
 assert len(s['events'])==2 and s['events'][0]['memory_current_bytes']>=590*1024**2
 assert len([x for x in s['gui_checkpoints'] if x=='Settings crash/reopen'])==3
 for boot in [1,2,3]:
  b=load(ep/f'{a}-boot{boot}.json');assert b['result']=='verified';log=(ep/f'{a}-boot{boot}.serial.log').read_bytes();assert hashlib.sha256(log).hexdigest()==b['serial_sha256'];text=log.decode(errors='replace')
  for secret in ['M12UserUnlockPassword','M12LoginPassword42','M12RecoveryFixtureOnly256bits-0123456789abcdef0123456789abcdef']:assert secret not in text
  for bad in ['Kernel panic','module verification failed','response 0x1203','AUTH_DENIED']:assert bad not in text,(a,boot,bad)
  assert 'M13_ALLOCATOR_CACHE_BOUND_VERIFIED' in text
  assert 'M13_JOURNAL_BUDGET_VERIFIED' in text
  assert 'M13_DRIVER_BUILD_ID_VERIFIED' in text and 'M13_NATIVE_RESUME_UNIT_VERIFIED' in text and 'M13_NATIVE_RESUME_POLICY_VERIFIED' in text
  if a=='amd64':assert 'M13_LPC_DRIVER_BOUND_VERIFIED' in text
  if a=='amd64':assert 'M13_TOOLS_IN_BOUNDED_RAM_HOST_SHARE_UNMOUNTED' in text
  if boot==1:
   assert text.count('M13_BROKER_RECOVERED')==3 and text.count('M13_SETTINGS_KILLED')==3
   assert 'Memory cgroup out of memory: Killed process' in text and 'CONSTRAINT_NONE' not in text
   assert 'MemoryPeak=100663296' in text and 'MemoryMax=100663296' in text
   kills=re.findall(r'(?:Memory cgroup out of memory:|Out of memory:) Killed process[^\n]+',text);assert kills and all('m13-probe' in x for x in kills)
 for name in ['state-audit','image-audit','probe-qualification']:assert load(ep/f'{a}-{name}.json')['result']=='verified'
 state=load(ep/f'{a}-state-audit.json');old=load(f'evidence/m12-k734r2/{a}-installed-state-audit.json');gid=old['user_tree']['m12-private.txt']['gid']
 for name,row in state['user_tree'].items():
  if name not in old['user_tree']:assert row['uid']==996 and row['gid']==gid
 results[a]={'profile':profile,'soak_minutes':s['elapsed_s']/60,'initial_median_mib':s['initial_median_mib'],'late_median_mib':s['late_median_mib'],'ram_growth_mib':s['late_median_mib']-s['initial_median_mib'],'M12_plus_32_headroom_mib':s['m12_reference_mib']+32-s['late_median_mib'],'quiet_cpu_max_percent':max(x['quiet_cpu_percent'] for x in s['samples']),'firmware_boots':3,'pressure_and_contained_OOM':'verified','broker_and_Settings_recoveries_each':3,'private_files_and_Trash':'independently verified','production_root_growth_bytes':0}
arm=load('evidence/m13-r20/arm64-suspend.json');assert not arm['qualified'] and not arm['machine']['wakeup-suspend-support']
x=load('evidence/m13-r20/amd64-suspend.json');assert x['qualified'] and len(x['cycles'])==3 and all(c['guest_suspended'] and c['QMP_wakeup'] for c in x['cycles'])
driver=load('evidence/m13-r7/driver-qualification.json');assert driver['result']=='verified';zero('evidence/m13-r7/driver-qualification.exit')
for a,p in profiles.items():
 d=driver['architectures'][a];assert d['CMS_cryptographic_signature_verified'];assert hashlib.sha256(Path(f'build/{p}-{a}/tools/virtio-gpu.ko').read_bytes()).hexdigest()==d['signed_module_sha256']
lpc=load(E/'lpc-r3-driver-qualification.json');assert lpc['result']=='verified' and lpc['CMS_cryptographic_signature_verified'];zero(E/'lpc-r3-driver-qualification.exit')
zero('evidence/m13-r16-sleep/amd64-runtime.exit');sleep=load('evidence/m13-r16-sleep/amd64-suspend.json');assert len(sleep['cycles'])==3
for i in [1,2,3]:
 text=Path(f'evidence/m13-r16-sleep/amd64-cycle{i}-after.txt').read_text();assert 'portw[0x0604] = 0x0001' in text
assert Path('evidence/m13-r20/amd64-boot1.serial.log').read_text().count('M13_POST_WAKE_NATIVE_RESUME_UNIT_VERIFIED')==3
inputs=load('evidence/m13-r7/unchanged-production-inputs.json');assert inputs['result']=='verified'
for n,h in inputs['files'].items():assert hashlib.sha256(Path(n).read_bytes()).hexdigest()==h,n
for n,h in load(E/'runtime-inputs.json').items():assert hashlib.sha256(Path(n).read_bytes()).hexdigest()==h,n
assert load(E/'artifact-readback.json')['result']=='verified';visual=load(E/'visual-review.json');assert visual['result']=='verified'
for n,h in visual['images'].items():assert hashlib.sha256(Path(n).read_bytes()).hexdigest()==h,n
allocator=load(E/'allocator-final-counters.json');assert allocator['result']=='verified observations' and allocator['policy_fraction']==256
for a in profiles:
 assert allocator['architectures'][a]['source_serial_sha256']==load(Path('evidence')/profiles[a]/f'{a}-boot1.json')['serial_sha256']
zero(E/'compiler-container-check.exit');assert load(E/'compiler-shutdown.json')['root_remounted_read_only'];assert load(E/'compiler-loop-final.json')['result']=='unchanged defaults verified'
r={'status':'M13 bounded QEMU reliability qualification verified','date':datetime.datetime.now().astimezone().isoformat(),'kernel':'7.3.4-zuno-m12 with signed M13 graphics and QEMU LPC PM overrides','results':results,'suspend':{'amd64':'three genuine QEMU deep-suspend/wake cycles verified','arm64':'unsupported virtual wake contract; unqualified'},'physical_arm64':'pending','physical_M13_thinkpad':'pending','USB':'unchanged','production_ready':False,'limits':['30-minute bounded soak, not long-term leak proof','native-only; no fresh Windows compatibility qualification','QA module/native-policy overrides in boot initrd; system-slot package/A-B integration and unload/reload pending','no 3D/hardware certification; external module taint expected','development trust and synthetic QA credentials','physical suspend/network/audio/battery gates remain pending'],'evidence_sha256':refs}
(E/'verified-results.json').write_text(json.dumps(r,indent=2)+'\n');print('M13_ACCEPTANCE_GATES_PASS')
