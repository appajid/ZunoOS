from pathlib import Path
import json,hashlib,re,statistics,datetime
BASE=Path('evidence/m14.1-r5');E=BASE;F=Path('evidence/m14.1-final');refs={};results={}
def load(p):
 p=Path(p);b=p.read_bytes();refs[str(p)]=hashlib.sha256(b).hexdigest();return json.loads(b)
def zero(p):
 p=Path(p);assert p.read_text().strip()=='0',p;refs[str(p)]=hashlib.sha256(p.read_bytes()).hexdigest()
old=load('evidence/m13-final/verified-results.json')
for a in ['arm64','amd64']:
 profile='m14-r5' if a=='arm64' else 'm14-r6';E=BASE if a=='arm64' else Path('evidence/m14.1-r6');D=Path(f'build/{profile}-{a}');zero(BASE/f'{a}-payload-audit.exit');zero(E/f'{a}-ready.exit');zero(BASE/f'{a}-updater-build.exit');q=load(BASE/f'{a}-updater-qualification.json');assert q['result']=='verified' and q['bytes']<=512*1024 and q['max_load_alignment']<=4096;cases={}
 baseline=load(f'evidence/m12-k734r2/{a}-installed-state-audit.json')
 for c in ['user','recovery','update','badboot','module-reload','signature-rejected']:
  zero(E/f'{a}-{c}-runtime.exit');zero(E/f'{a}-{c}-audit.exit');zero(E/f'{a}-{c}-grub-audit.exit');r=load(E/f'{a}-{c}.json');assert r['result']=='verified'
  log=(E/f'{a}-{c}.serial.log').read_bytes();assert hashlib.sha256(log).hexdigest()==r['serial_sha256'];s=log.decode(errors='replace')
  for bad in ['Kernel panic','module verification failed','response 0x1203','M12_PRIVACY_FAILED','AUTH_DENIED','M13_TRANSIENT_OBSERVER_BOUND','M12UserUnlockPassword','M12LoginPassword42','M12RecoveryFixtureOnly256bits-0123456789abcdef0123456789abcdef']:assert bad not in s,(a,c,bad)
  if c!='signature-rejected':assert 'M14_NORMAL_SLOT_INTEGRATION_VERIFIED' in s and 'M14_UPDATER_IDLE_NO_DAEMON' in s
  assert 'CONFIRM_MARKED slot=A direct_dbus=1' in s
  if c=='update':assert 'CONFIRM_MARKED slot=B direct_dbus=1' in s
  if c=='badboot':assert 'CONFIRM_MARKED slot=B' not in s
  if c=='module-reload':assert 'M14_MODULE_RELOAD_VERIFIED' in s and 'ordinary root module unload/reload and compositor restart' in r['checks']
  state=load(E/f'{a}-{c}-state-audit.json');assert state['machine_id']==baseline['machine_id'] and state['shadow_sha256']==baseline['shadow_sha256']
  for n,v in baseline['user_tree'].items():assert state['user_tree'][n]==v,(a,c,n)
  for k in ['gpt-audit','slots-audit']:assert load(E/f'{a}-{c}-{k}.json')['result']=='verified'
  cases[c]='verified'
 s=(E/f'{a}-user.serial.log').read_text(errors='replace');tot=list(map(int,re.findall(r'MemTotal:\s+(\d+) kB',s)));av=list(map(int,re.findall(r'MemAvailable:\s+(\d+) kB',s)));assert len(tot)==len(av)==3
 ram=[(t-v)/1024 for t,v in zip(tot,av)];cpu=[list(map(int,x.split())) for x in re.findall(r'\bcpu\s+((?:\d+\s+){3,}\d+)',s)];assert len(cpu)==12
 busy=[]
 for x,y in zip(cpu[::2],cpu[1::2]):
  d=[b-a for a,b in zip(x[:8],y[:8])];n=sum(d);assert n>0;busy.append(100*(n-d[3]-d[4])/n)
 assert statistics.median(ram)<=old['results'][a]['late_median_mib']+16 and max(busy)<=3,(a,ram,busy)
 base=load(f'build/m12-k734r2-{a}/payload-image-hashes.json')['v1']['bytes'];new=(D/'root-v1.squashfs').stat().st_size;assert new-base<=4*1024**2
 results[a]={'profile':f'{profile}-{a}','updater_bytes':q['bytes'],'updater_sha256':q['sha256'],'updater_max_load_alignment':q['max_load_alignment'],'cases':cases,'idle_ram_mib':ram,'idle_median_mib':statistics.median(ram),'quiet_cpu_percent':busy,'root_bytes':new,'root_growth_bytes':new-base,'platform_package_bytes':next(D.glob('*.deb')).stat().st_size,'kernel':'7.3.4-zuno-m12','normal_initrd_no_M13_override':True}
E=BASE
assert load(F/'x86-input-transfer-final.json')['result']=='verified'
for p,h in load('evidence/m14.1-r6/runtime-inputs.json').items():assert hashlib.sha256(Path(p).read_bytes()).hexdigest()==h,p
gpu=load('evidence/m13-r7/driver-qualification.json');assert gpu['result']=='verified'
for a in ['arm64','amd64']:
 assert gpu['architectures'][a]['CMS_cryptographic_signature_verified'];q=Path(f'build/m13-gpu-r2-{a}/virtio-gpu.ko');assert hashlib.sha256(q.read_bytes()).hexdigest()==gpu['architectures'][a]['signed_module_sha256']
lpc=load('evidence/m13-final/lpc-r3-driver-qualification.json');assert lpc['CMS_cryptographic_signature_verified'];assert hashlib.sha256(Path('build/m13-lpc-r3-amd64/lpc_ich.ko').read_bytes()).hexdigest()==lpc['module_sha256']
for p,h in load('evidence/m13-r7/unchanged-production-inputs.json')['files'].items():assert hashlib.sha256(Path(p).read_bytes()).hexdigest()==h,p
for p,h in load(E/'runtime-inputs.json').items():assert hashlib.sha256(Path(p).read_bytes()).hexdigest()==h,p
native=load(E/'native-elf-audit.json');assert native['result']=='verified'
assert all(len(native['architectures'][a])==15 for a in ['arm64','amd64'])
assert load(F/'artifact-readback.json')['result']=='verified'
assert load(F/'visual-review.json')['result']=='verified'
for p,h in load(F/'visual-review.json')['images'].items():assert hashlib.sha256(Path(p).read_bytes()).hexdigest()==h
zero(F/'compiler-container-check.exit');assert load(F/'compiler-shutdown.json')['root_remounted_read_only']
assert load(F/'compiler-loop-final.json')['result']=='unchanged defaults verified'
(F/'verified-results.json').write_text(json.dumps({'status':'M14.1 bounded normal-slot integration verified','date':datetime.datetime.now().astimezone().isoformat(),'results':results,'production_release_approved':False,'physical_arm64':'pending','physical_M14_thinkpad':'pending','USB':'unchanged','limits':['QA agents and synthetic credentials remain','development update trust; no Secure Boot claim','native-only; Wine/translation excluded; M11 compatibility remains separate', 'one versioned Rust updater changes: typed direct Mark confirmation; other inherited project ELF bytes unchanged','M13 virtual suspend component qualification reused; no fresh M14 sleep or physical latency claim','heavy external-drive contention exceeded install cap in stress pilot; controlled-I/O retry qualified, contention performance remains open','broader M14 release review remains open'],'evidence_sha256':refs},indent=2)+'\n');print('M14_1_ACCEPTANCE_PASS')
