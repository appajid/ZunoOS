#!/usr/bin/env python3
from pathlib import Path
import json,hashlib,re,datetime
E=Path('evidence/m13-r3');refs={};results={}
def load(p):
 p=Path(p);b=p.read_bytes();refs[str(p)]=hashlib.sha256(b).hexdigest();return json.loads(b)
def zero(p):assert Path(p).read_text().strip()=='0',p
for a in ['arm64','amd64']:
 for name in ['runtime','audit','probe-qualification']:zero(E/f'{a}-{name}.exit')
 s=load(E/f'{a}-soak.json');assert s['result']=='verified' and s['elapsed_s']>=1800 and len(s['samples'])==7
 assert s['late_median_mib']<=s['m12_reference_mib']+32 and s['late_median_mib']-s['initial_median_mib']<=16
 assert max(x['quiet_cpu_percent'] for x in s['samples'])<=3
 procs=s['samples'][0]['first']['procs']
 for w in s['samples']:
  for end in ['first','last']:
   for n,v in w[end]['procs'].items():assert v['pid']==procs[n]['pid'] and v['fds']<=procs[n]['fds']+4 and v['rss_kib']<=procs[n]['rss_kib']+8192
 assert len(s['events'])==2 and s['events'][0]['memory_current_bytes']>=590*1024**2
 assert len([x for x in s['gui_checkpoints'] if x=='Settings crash/reopen'])==3
 for boot in [1,2,3]:
  b=load(E/f'{a}-boot{boot}.json');assert b['result']=='verified'
  log=(E/f'{a}-boot{boot}.serial.log').read_bytes();assert hashlib.sha256(log).hexdigest()==b['serial_sha256']
  text=log.decode(errors='replace');assert 'Kernel panic' not in text
  for secret in ['M12UserUnlockPassword','M12LoginPassword42','M12RecoveryFixtureOnly256bits-0123456789abcdef0123456789abcdef']:assert secret not in text
  if boot==1:
   assert text.count('M13_BROKER_RECOVERED')==3 and text.count('M13_SETTINGS_KILLED')==3
   assert 'Memory cgroup out of memory: Killed process' in text and 'CONSTRAINT_NONE' not in text
   assert 'MemoryPeak=100663296' in text and 'MemoryMax=100663296' in text
   kills=re.findall(r'(?:Memory cgroup out of memory:|Out of memory:) Killed process[^\n]+',text);assert kills and all('m13-probe' in x for x in kills),kills
 for name in ['state-audit','image-audit','probe-qualification']:assert load(E/f'{a}-{name}.json')['result']=='verified'
 state=load(E/f'{a}-state-audit.json');old=load(f'evidence/m12-k734r2/{a}-installed-state-audit.json');gid=old['user_tree']['m12-private.txt']['gid']
 for name,row in state['user_tree'].items():
  if name not in old['user_tree']:assert row['uid']==996 and row['gid']==gid,(a,name,row)
 results[a]={'soak_minutes':s['elapsed_s']/60,'initial_median_mib':s['initial_median_mib'],'late_median_mib':s['late_median_mib'],'ram_growth_mib':s['late_median_mib']-s['initial_median_mib'],'quiet_cpu_max_percent':max(x['quiet_cpu_percent'] for x in s['samples']),'firmware_boots':3,'pressure_and_contained_OOM':'verified','broker_and_Settings_recoveries_each':3,'private_files_and_Trash':'independently verified','production_root_growth_bytes':0}
arm=load(E/'arm64-suspend.json');assert not arm['qualified'] and not arm['machine']['wakeup-suspend-support']
x=load('evidence/m13-r4/amd64-suspend.json');assert x['qualified'] and len(x['cycles'])==3
zero('evidence/m13-r4/amd64-audit.exit');assert load('evidence/m13-r4/amd64-state-audit.json')['result']=='verified';assert load('evidence/m13-r4/amd64-image-audit.json')['result']=='verified'
zero('evidence/m13-r4/amd64-runtime.exit');assert load('evidence/m13-r4/amd64-boot2.json')['result']=='verified'
inputs=load(E/'unchanged-production-inputs.json');assert inputs['result']=='verified'
for name,h in inputs['files'].items():assert hashlib.sha256(Path(name).read_bytes()).hexdigest()==h,name
assert load(E/'artifact-readback.json')['result']=='verified'
assert load(E/'supplemental-readback.json')['result']=='verified'
zero(E/'compiler-container-check.exit');assert load(E/'compiler-shutdown.json')['root_remounted_read_only'];assert load(E/'compiler-loop-final.json')['result']=='unchanged defaults verified'
r={'status':'M13 bounded QEMU reliability qualification verified','date':datetime.datetime.now().astimezone().isoformat(),'kernel':'7.3.4-zuno-m12','results':results,'suspend':{'amd64':'three genuine QEMU deep-suspend/wake cycles verified','arm64':'unsupported virtual wake contract; unqualified'},'physical_arm64':'pending','physical_M13_thinkpad':'pending','USB':'unchanged','production_ready':False,'limits':['30-minute bounded soak, not long-term leak proof','native-only; no fresh Windows compatibility qualification','no guest networking/hardware certification','development trust and synthetic QA credentials','physical suspend/network/audio/battery gates remain pending'],'evidence_sha256':refs}
(E/'verified-results.json').write_text(json.dumps(r,indent=2)+'\n');print('M13_ACCEPTANCE_GATES_PASS')
