from pathlib import Path
import json,hashlib,re,statistics,datetime
E=Path('evidence/m14.4-r3');refs={};results={}
def load(p):
 p=Path(p);b=p.read_bytes();refs[str(p)]=hashlib.sha256(b).hexdigest();return json.loads(b)
def zero(p):
 p=Path(p);assert p.read_text().strip()=='0',p;refs[str(p)]=hashlib.sha256(p.read_bytes()).hexdigest()
old=load('evidence/m14.3-r3/verified-results.json');zero(E/'all-audits.exit');zero(E/'compiler-build.exit')
for a in ['arm64','amd64']:
 D=Path(f'build/m144-r3-{a}');zero(E/f'{a}-ready.exit');zero(E/f'{a}-runtime.exit');zero(E/f'{a}-payload-audit.exit')
 zero(E/f'{a}-module-build.exit');zero(E/f'{a}-source-proof.exit')
 q=load(E/f'{a}-module-provenance.json');assert q['result']=='verified' and q['baseline_recompile_byte_identical'] and q['4KiB_WX_NX_RELRO']
 assert q['bytes']<=256*1024 and q['bytes']<=Path(f'build/m10.10-final-{a}/desktop-shell.so').stat().st_size+32768
 assert hashlib.sha256((D/'desktop-shell.so').read_bytes()).hexdigest()==q['sha256']
 assert (D/'runtime-probe').read_bytes()==Path(f'build/m143-r3-{a}/runtime-probe').read_bytes()
 assert (D/'zuno-update').read_bytes()==Path(f'build/m143-r3-{a}/zuno-update').read_bytes()
 baseline=load(f'evidence/m12-k734r2/{a}-installed-state-audit.json');cases={}
 for c in ['user','recovery','update','badboot','signature-rejected']:
  zero(E/f'{a}-{c}-runtime.exit');zero(E/f'{a}-{c}-audit.exit');zero(E/f'{a}-{c}-grub-audit.exit');r=load(E/f'{a}-{c}.json');assert r['result']=='verified'
  log=(E/f'{a}-{c}.serial.log').read_bytes();assert hashlib.sha256(log).hexdigest()==r['serial_sha256'];s=log.decode(errors='replace')
  for bad in ['Kernel panic','module verification failed','response 0x1203','M12_PRIVACY_FAILED','BUG: finalizing a layer','BUG: layer_list','Segmentation fault','segfault at','status=11/SEGV','code=dumped','general protection fault','Internal error: Oops','Out of memory: Killed process','dumped core','M12UserUnlockPassword','M12LoginPassword42','M12RecoveryFixtureOnly256bits-0123456789abcdef0123456789abcdef','wrong permissions on runtime directory','wrong ownership on runtime directory','Unix access mode must be 0700','warning: XDG_RUNTIME_DIR']:assert bad not in s,(a,c,bad)
  assert s.count('AUTH_DENIED')==(1 if c=='user' else 0)
  assert 'ZUNO_M144 TEARDOWN_COMPLETE' in s
  assert 'CONFIRM_MARKED slot=A direct_dbus=1' in s
  if c!='signature-rejected':
   for marker in ['M143_RUNTIME_MODE_VERIFIED','M14_NORMAL_SLOT_INTEGRATION_VERIFIED','M14_UPDATER_IDLE_NO_DAEMON','AUTH_SUCCESS','M144_PRIVATE_PLUGIN_MAPPED']:assert marker in s,(a,c,marker)
  if c=='update':assert 'CONFIRM_MARKED slot=B direct_dbus=1' in s and 'INSTALL_WORKER_COMPLETE verified_exit=0' in s
  if c=='badboot':assert 'CONFIRM_MARKED slot=B' not in s and 'M142_MISSING_REFUSED' in s and 'STAGE_INTERRUPTED reboot_allowed=0' in s
  if c=='signature-rejected':assert 'signature verification failed:' in s.lower() and 'GRUB_SELECT slot=B' not in s and 'INSTALL_WORKER_FAILED' in s
  if c=='user':
   for marker in ['M143_ISOLATION_VERIFIED','M143_CONNECT_ALLOWED','M143_CONNECT_DENIED','M143_DIRECTORY_DENIED','M143_SESSION_RESTART_VERIFIED','M143_MISSING_ENDPOINT_RECOVERED','FILE_READ opened=1','M5_PORTAL_GRANTED file=welcome.txt readonly=1','RESTORE opened=1 grant=none']:assert marker in s,(a,marker)
   assert s.count('M143_ISOLATION_VERIFIED')==5 and s.count('M143_CONNECT_ALLOWED')==5 and s.count('M143_CONNECT_DENIED')==15 and s.count('M143_DIRECTORY_DENIED')==20
   for marker in ['M144_QUICK_RESTART_DONE','M144_LOCKED_RESTART_DONE','AUTH_DENIED','ZUNO_M144 CLOSE_FADE_STARTED']:assert marker in s
   reaped=list(map(int,re.findall(r'PENDING_FADES_REAPED count=(\d+)',s)));assert reaped and max(reaped)>=1,(a,reaped)
   assert s.count('ZUNO_M144 TEARDOWN_COMPLETE')>=6 and s.count('AUTH_SUCCESS')==2
   endpoints=re.findall(r'M143_SOCKET_INODE (\d+:\d+) app_pid=(\d+)',s);assert len(endpoints)==5 and len({x[0] for x in endpoints[:4]})==4 and endpoints[3][0]==endpoints[4][0] and len({x[1] for x in endpoints})==5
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
 results[a]={'profile':f'm144-r3-{a}','cases':cases,'idle_ram_mib':ram,'idle_median_mib':statistics.median(ram),'quiet_cpu_percent':quiet,'root_bytes':(D/'root-v1.squashfs').stat().st_size,'root_growth_from_M14_3_bytes':growth,'module_bytes':q['bytes'],'module_sha256':q['sha256'],'kernel':'7.3.4-zuno-m12','no_new_idle_daemon':True}
for p,h in load(E/'runtime-inputs.json').items():assert hashlib.sha256(Path(p).read_bytes()).hexdigest()==h,p
for p,h in load('evidence/m13-r7/unchanged-production-inputs.json')['files'].items():assert hashlib.sha256(Path(p).read_bytes()).hexdigest()==h,p
assert load(E/'package-audit.json')['result']=='verified'
assert load(E/'upstream-source-audit.json')['result']=='verified'
for n in ['native-elf-audit','compiled-source-provenance','artifact-readback','visual-review']:assert load(E/(n+'.json'))['result']=='verified'
for p,h in load(E/'visual-review.json')['images'].items():assert hashlib.sha256(Path(p).read_bytes()).hexdigest()==h
zero(E/'compiler-container-check.exit');assert load(E/'compiler-shutdown.json')['root_remounted_read_only'];assert load(E/'compiler-loop-final.json')['result']=='unchanged defaults verified'
(E/'verified-results.json').write_text(json.dumps({'status':'M14.4 bounded compositor teardown verified','date':datetime.datetime.now().astimezone().isoformat(),'results':results,'production_release_approved':False,'physical_ARM64':'pending','physical_ThinkPad_M14':'pending','USB':'unchanged','scope':'Bounded compositor teardown fix, preserved runtime isolation and authentication; native-only development-trust QEMU profiles.','limits':['No new production release or hardware qualification','No new Windows/macOS or suspend qualification','QA observer and Rust probe remain development fixtures','Retained RuntimeDirectoryPreserve=yes is not full login-session lifecycle compliance','Existing session/a11y buses and broker permissions remain separate IPC policies','Production trust and removal of QA controls remain pending'],'evidence_sha256':refs},indent=2)+'\n');print('M143_ACCEPTANCE_PASS')
