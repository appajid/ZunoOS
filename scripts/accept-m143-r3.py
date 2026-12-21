from pathlib import Path
import json,hashlib,re,statistics,datetime
E=Path('evidence/m14.3-r3');refs={};results={}
def load(p):
 p=Path(p);b=p.read_bytes();refs[str(p)]=hashlib.sha256(b).hexdigest();return json.loads(b)
def zero(p):
 p=Path(p);assert p.read_text().strip()=='0',p;refs[str(p)]=hashlib.sha256(p.read_bytes()).hexdigest()
zero(E/'probe-clean-build.exit');assert all(('M143_CLEAN_PROBE_IDENTICAL '+a) in (E/'probe-clean-build.log').read_text() for a in ['arm64','amd64']);assert load(E/'input-transfer.json')['OS_bytes_unchanged']
old=load('evidence/m14.2-r5/verified-results.json');zero(E/'all-audits.exit');zero(E/'compiler-build.exit')
for a in ['arm64','amd64']:
 D=Path(f'build/m143-r3-{a}');zero(E/f'{a}-ready.exit');zero(E/f'{a}-runtime.exit');zero(E/f'{a}-payload-audit.exit')
 q=load(E/f'{a}-probe-build.json');assert q['result']=='verified' and q['bytes']<=256*1024 and q['4KiB_WX_NX_RELRO']
 assert hashlib.sha256((D/'runtime-probe').read_bytes()).hexdigest()==q['sha256']
 assert hashlib.sha256(Path('tests/m143/runtime-probe-r3.rs').read_bytes()).hexdigest()==q['source_sha256']
 assert (D/'zuno-update').read_bytes()==Path(f'build/m142-r5-{a}/zuno-update').read_bytes()
 baseline=load(f'evidence/m12-k734r2/{a}-installed-state-audit.json');cases={}
 for c in ['user','recovery','update','badboot','signature-rejected']:
  zero(E/f'{a}-{c}-runtime.exit');zero(E/f'{a}-{c}-audit.exit');zero(E/f'{a}-{c}-grub-audit.exit');r=load(E/f'{a}-{c}.json');assert r['result']=='verified'
  log=(E/f'{a}-{c}.serial.log').read_bytes();assert hashlib.sha256(log).hexdigest()==r['serial_sha256'];s=log.decode(errors='replace')
  for bad in ['Kernel panic','module verification failed','response 0x1203','M12_PRIVACY_FAILED','AUTH_DENIED','M12UserUnlockPassword','M12LoginPassword42','M12RecoveryFixtureOnly256bits-0123456789abcdef0123456789abcdef','wrong permissions on runtime directory','wrong ownership on runtime directory','Unix access mode must be 0700','warning: XDG_RUNTIME_DIR']:assert bad not in s,(a,c,bad)
  assert 'CONFIRM_MARKED slot=A direct_dbus=1' in s
  if c!='signature-rejected':
   for marker in ['M143_RUNTIME_MODE_VERIFIED','M14_NORMAL_SLOT_INTEGRATION_VERIFIED','M14_UPDATER_IDLE_NO_DAEMON','AUTH_SUCCESS']:assert marker in s,(a,c,marker)
  if c=='update':assert 'CONFIRM_MARKED slot=B direct_dbus=1' in s and 'INSTALL_WORKER_COMPLETE verified_exit=0' in s
  if c=='badboot':assert 'CONFIRM_MARKED slot=B' not in s and 'M142_MISSING_REFUSED' in s and 'STAGE_INTERRUPTED reboot_allowed=0' in s
  if c=='signature-rejected':assert 'signature verification failed:' in s.lower() and 'GRUB_SELECT slot=B' not in s and 'INSTALL_WORKER_FAILED' in s
  if c=='user':
   for marker in ['M143_ISOLATION_VERIFIED','M143_CONNECT_ALLOWED','M143_CONNECT_DENIED','M143_DIRECTORY_DENIED','M143_SESSION_RESTART_VERIFIED','M143_MISSING_ENDPOINT_RECOVERED','FILE_READ opened=1','M5_PORTAL_GRANTED file=welcome.txt readonly=1','RESTORE opened=1 grant=none']:assert marker in s,(a,marker)
   assert s.count('M143_ISOLATION_VERIFIED')==3 and s.count('M143_CONNECT_ALLOWED')==3 and s.count('M143_CONNECT_DENIED')==9 and s.count('M143_DIRECTORY_DENIED')==12
   endpoints=re.findall(r'M143_SOCKET_INODE (\d+:\d+) app_pid=(\d+)',s);assert len(endpoints)==3 and endpoints[0][0]!=endpoints[1][0] and endpoints[1][0]==endpoints[2][0] and len({x[1] for x in endpoints})==3
   assert 'Failed at step NAMESPACE' in s or 'Failed to set up mount namespacing' in s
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
 results[a]={'profile':f'm143-r3-{a}','cases':cases,'idle_ram_mib':ram,'idle_median_mib':statistics.median(ram),'quiet_cpu_percent':quiet,'root_bytes':(D/'root-v1.squashfs').stat().st_size,'root_growth_from_M14_2_bytes':growth,'probe_bytes':q['bytes'],'probe_sha256':q['sha256'],'kernel':'7.3.4-zuno-m12','no_new_idle_daemon':True}
for p,h in load(E/'runtime-inputs.json').items():assert hashlib.sha256(Path(p).read_bytes()).hexdigest()==h,p
for p,h in load('evidence/m13-r7/unchanged-production-inputs.json')['files'].items():assert hashlib.sha256(Path(p).read_bytes()).hexdigest()==h,p
assert load(E/'package-audit.json')['result']=='verified'
assert load(E/'known-diagnostics.json')['result']=='disclosed inherited diagnostic'
for n in ['native-elf-audit','compiled-source-provenance','artifact-readback','visual-review']:assert load(E/(n+'.json'))['result']=='verified'
for p,h in load(E/'visual-review.json')['images'].items():assert hashlib.sha256(Path(p).read_bytes()).hexdigest()==h
zero(E/'compiler-container-check.exit');assert load(E/'compiler-shutdown.json')['root_remounted_read_only'];assert load(E/'compiler-loop-final.json')['result']=='unchanged defaults verified'
(E/'verified-results.json').write_text(json.dumps({'status':'M14.3 bounded session-runtime isolation verified','date':datetime.datetime.now().astimezone().isoformat(),'results':results,'production_release_approved':False,'physical_ARM64':'pending','physical_ThinkPad_M14':'pending','USB':'unchanged','scope':'Service-account runtime directory boundary with one mandatory Wayland socket bind; same-UID processes are not isolated from one another. Development-trust native-only QEMU profiles.','limits':['No new production release or hardware qualification','No new Windows/macOS or suspend qualification','QA observer and Rust probe remain development fixtures','Retained session RuntimeDirectoryPreserve=yes is not full login-session lifecycle compliance','Existing session/a11y buses and broker permissions remain separate IPC policies','Production trust and removal of QA controls remain pending'],'evidence_sha256':refs},indent=2)+'\n');print('M143_ACCEPTANCE_PASS')
