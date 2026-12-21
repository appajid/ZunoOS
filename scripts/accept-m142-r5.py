from pathlib import Path
import json,hashlib,re,statistics,datetime
E=Path('evidence/m14.2-r5');refs={};results={}
def load(p):
 p=Path(p);b=p.read_bytes();refs[str(p)]=hashlib.sha256(b).hexdigest();return json.loads(b)
def zero(p):
 p=Path(p);assert p.read_text().strip()=='0',p;refs[str(p)]=hashlib.sha256(p.read_bytes()).hexdigest()
old=load('evidence/m14.1-final/verified-results.json')
zero(E/'all-audits.exit')
for a in ['arm64','amd64']:
 D=Path(f'build/m142-r5-{a}');zero(E/f'{a}-ready.exit');zero(E/f'{a}-updater-build.exit');zero(E/f'{a}-runtime.exit');zero(E/f'{a}-payload-audit.exit')
 q=load(E/f'{a}-updater-qualification.json');assert q['result']=='verified' and q['bytes']<=512*1024 and q['max_load_alignment']<=4096 and q['five_unit_tests']
 assert '5 passed; 0 failed' in (E/f'{a}-updater-build.log').read_text()
 assert hashlib.sha256((D/'zuno-update').read_bytes()).hexdigest()==q['sha256']
 baseline=load(f'evidence/m12-k734r2/{a}-installed-state-audit.json');cases={}
 for c in ['user','recovery','update','badboot','module-reload','signature-rejected','stalled-update','interrupted-update']:
  zero(E/f'{a}-{c}-runtime.exit');zero(E/f'{a}-{c}-audit.exit');zero(E/f'{a}-{c}-grub-audit.exit');r=load(E/f'{a}-{c}.json');assert r['result']=='verified'
  log=(E/f'{a}-{c}.serial.log').read_bytes();assert hashlib.sha256(log).hexdigest()==r['serial_sha256'];s=log.decode(errors='replace')
  for bad in ['Kernel panic','module verification failed','response 0x1203','M12_PRIVACY_FAILED','AUTH_DENIED','M13_TRANSIENT_OBSERVER_BOUND','M12UserUnlockPassword','M12LoginPassword42','M12RecoveryFixtureOnly256bits-0123456789abcdef0123456789abcdef']:assert bad not in s,(a,c,bad)
  assert 'CONFIRM_MARKED slot=A direct_dbus=1' in s
  if c!='signature-rejected':assert 'M14_NORMAL_SLOT_INTEGRATION_VERIFIED' in s and 'M14_UPDATER_IDLE_NO_DAEMON' in s
  if c in ['update','stalled-update','interrupted-update']:assert 'CONFIRM_MARKED slot=B direct_dbus=1' in s and 'INSTALL_WORKER_COMPLETE verified_exit=0' in s
  if c=='badboot':assert 'CONFIRM_MARKED slot=B' not in s and 'M142_MISSING_REFUSED' in s and 'STAGE_INTERRUPTED reboot_allowed=0' in s
  if c=='module-reload':assert 'M14_MODULE_RELOAD_VERIFIED' in s
  if c=='signature-rejected':assert 'signature verification failed:' in s.lower() and 'GRUB_SELECT slot=B' not in s and 'INSTALL_WORKER_FAILED' in s
  if c=='stalled-update':
   for marker in ['M142_RAUC_STOPPED','M142_CALLER_EXIT=75','M142_BUSY_REFUSED_UNCHANGED','M142_STATUS_EXIT=75','M142_RAUC_CONTINUED','M142_STATUS_EXIT=0']:assert marker in s,(a,marker)
   assert s.index('STAGE_PENDING')<s.index('M142_RAUC_CONTINUED')<s.index('INSTALL_WORKER_COMPLETE')<s.index('STAGE_COMPLETE')<s.index('GRUB_SELECT slot=B')
   peaks=list(map(int,re.findall(r'MemoryPeak=(\d+)',s)));assert peaks and max(peaks)<=64*1024**2
   busy=r['external_read_load'];assert busy['result']=='verified' and busy['bytes_read']>=128*1024**2 and busy['seconds']>=30 and busy['one_reader_F_NOCACHE']
  if c=='interrupted-update':
   for marker in ['M142_WORKER_INTERRUPTED','M142_CALLER_EXIT=1','STAGE_INTERRUPTED reboot_allowed=0','M142_BUSY_REFUSED_UNCHANGED','M142_RAUC_CONTINUED']:assert marker in s
   assert s.index('STAGE_INTERRUPTED')<s.index('M142_RAUC_CONTINUED')<s.index('INSTALL_WORKER_COMPLETE')<s.index('GRUB_SELECT slot=B')
  state=load(E/f'{a}-{c}-state-audit.json');assert state['machine_id']==baseline['machine_id'] and state['shadow_sha256']==baseline['shadow_sha256']
  for n,v in baseline['user_tree'].items():assert state['user_tree'][n]==v,(a,c,n)
  for k in ['gpt-audit','slots-audit']:assert load(E/f'{a}-{c}-{k}.json')['result']=='verified'
  cases[c]='verified'
 s=(E/f'{a}-user.serial.log').read_text(errors='replace');t=list(map(int,re.findall(r'MemTotal:\s+(\d+) kB',s)));v=list(map(int,re.findall(r'MemAvailable:\s+(\d+) kB',s)));assert len(t)==len(v)==3
 ram=[(x-y)/1024 for x,y in zip(t,v)];cpu=[list(map(int,x.split())) for x in re.findall(r'\bcpu\s+((?:\d+\s+){3,}\d+)',s)];assert len(cpu)==12;quiet=[]
 for x,y in zip(cpu[::2],cpu[1::2]):
  d=[b-a for a,b in zip(x[:8],y[:8])];n=sum(d);assert n>0;quiet.append(100*(n-d[3]-d[4])/n)
 assert statistics.median(ram)<=old['results'][a]['idle_median_mib']+16 and max(quiet)<=3,(a,ram,quiet)
 growth=(D/'root-v1.squashfs').stat().st_size-old['results'][a]['root_bytes'];assert growth<=4*1024**2
 results[a]={'profile':f'm142-r5-{a}','cases':cases,'idle_ram_mib':ram,'idle_median_mib':statistics.median(ram),'quiet_cpu_percent':quiet,'root_bytes':(D/'root-v1.squashfs').stat().st_size,'root_growth_from_M14_1_bytes':growth,'updater_bytes':q['bytes'],'updater_sha256':q['sha256'],'max_load_alignment':q['max_load_alignment'],'external_read_load':load(E/f'{a}-stalled-update.json')['external_read_load'],'kernel':'7.3.4-zuno-m12'}
for p,h in load(E/'runtime-inputs.json').items():assert hashlib.sha256(Path(p).read_bytes()).hexdigest()==h,p
for p,h in load('evidence/m13-r7/unchanged-production-inputs.json')['files'].items():assert hashlib.sha256(Path(p).read_bytes()).hexdigest()==h,p
assert load(E/'input-transfer.json')['result']=='verified'
for n in ['native-elf-audit','compiled-source-provenance','artifact-readback','visual-review']:assert load(E/(n+'.json'))['result']=='verified'
for p,h in load(E/'visual-review.json')['images'].items():assert hashlib.sha256(Path(p).read_bytes()).hexdigest()==h
zero(E/'compiler-container-check.exit');assert load(E/'compiler-shutdown.json')['root_remounted_read_only'];assert load(E/'compiler-loop-final.json')['result']=='unchanged defaults verified'
(E/'verified-results.json').write_text(json.dumps({'status':'M14.2 bounded slow-install lifecycle verified','date':datetime.datetime.now().astimezone().isoformat(),'results':results,'production_release_approved':False,'physical_ARM64':'pending','physical_ThinkPad_M14':'pending','USB':'unchanged','scope':'Native-only development-trust QA profiles; 180-second notification window with pending=75 replaces forced client termination; worker completion owns terminal result. No universal install-duration claim.','limits':['Heavy external-drive contention throughput remains unqualified','No new graphical update flow','Unavailable storage can leave on-demand worker pending until interrupted','Production update trust, QA-control removal and release recovery media remain pending','No new Windows/macOS compatibility or physical suspend qualification'],'evidence_sha256':refs},indent=2)+'\n');print('M142_ACCEPTANCE_PASS')
