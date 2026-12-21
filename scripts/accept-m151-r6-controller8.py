from pathlib import Path
import json,hashlib,re,statistics,datetime
E=Path('evidence/m15.1-r6');refs={};results={}
def skin_text(s):
 # Existing Session::event adds a monotonic timestamp before the detail fields.
 # Normalize only that field for exact skin predicates; raw logs/hashes stay intact.
 return re.sub(r'(ZUNO_M8 SKIN_(?:PUBLISH|WINDOW)) mono=\d+\.\d+ ',r'\1 ',s)

def load(p):
 p=Path(p);b=p.read_bytes();refs[str(p)]=hashlib.sha256(b).hexdigest();return json.loads(b)
def zero(p):
 p=Path(p);assert p.read_text().strip()=='0',p;refs[str(p)]=hashlib.sha256(p.read_bytes()).hexdigest()
zero(E/'arm64-preflight-r9.exit');zero(E/'amd64-preflight-r9.exit')
for a in ['arm64','amd64']:zero(E/f'{a}-final-native.exit')
prior=load('evidence/m15.1-input-menu-v1/verified-results.json');assert prior['status']=='compact input feature verified'
for name,digest in load('evidence/m15.1-input-menu-v1/runtime-inputs-r6.json').items():
 if name.startswith(('hardware-native/','config/input/')) and name!='hardware-native/desktop.cpp':assert hashlib.sha256(Path(name).read_bytes()).hexdigest()==digest,name
gallery=load(E/'gallery-fix-provenance.json');assert gallery['result']=='verified' and gallery['all_other_desktop_branches_identical'] and gallery['current_source_sha256']==hashlib.sha256(Path('hardware-native/desktop.cpp').read_bytes()).hexdigest()
compose=load(E/'compose-fix-provenance.json');assert compose['result']=='verified' and compose['new_sha256']==hashlib.sha256(Path('compositor/input/keyboard.cpp').read_bytes()).hexdigest()
assert (E/'gallery-before.exit').read_text().strip()=='1' and 'M151_GALLERY_BOUNDS_FAIL gallery paint stays out of status/dock gap' in (E/'gallery-before.log').read_text()
assert (E/'compose-before.exit').read_text().strip()=='1' and 'M151_INPUT_RULES_FAIL English retains Compose' in (E/'compose-before.log').read_text()
old=load('evidence/m14.10-r2/verified-results.json');zero(E/'all-audits.exit');zero(E/'compiler-continuation2.exit')
for a in ['arm64','amd64']:
 D=Path(f'build/m151-r6-{a}');zero(E/f'{a}-ready.exit');zero(E/f'{a}-runtime-r3.exit');zero(E/f'{a}-payload-audit.exit')
 q=load(f'evidence/m14.4-r3/{a}-module-provenance.json')
 assert (D/'desktop-shell.so').read_bytes()==Path(f'build/m1410-r2-{a}/desktop-shell.so').read_bytes()
 assert (D/'runtime-probe').read_bytes()==Path(f'build/m1410-r2-{a}/runtime-probe').read_bytes()
 assert (D/'zuno-update').read_bytes()==Path(f'build/m1410-r2-{a}/zuno-update').read_bytes()
 baseline=load(f'evidence/m12-k734r2/{a}-installed-state-audit.json');cases={}
 zero(E/f'{a}-input-headless.exit');assert load(E/f'{a}-r6-headless-protocol.json')['result']=='verified';assert load(E/f'{a}-rust-reuse.json')['result']=='verified'
 module=load(E/f'{a}-input-module.json');assert module['sha256']==hashlib.sha256((D/'keyboard.so').read_bytes()).hexdigest()
 assert 'M151_GALLERY_BOUNDS_PASS' in (E/f'{a}-preflight-r9.log').read_text()
 for c in ['normal-plain','normal-flag']:
  zero(E/f'{a}-{c}-runtime.exit');zero(E/f'{a}-{c}-audit.exit');zero(E/f'{a}-{c}-grub-audit.exit')
  r=load(E/f'{a}-{c}.json');assert r['result']=='verified' and r['QA_protocol_bytes']==0 and r['skin_verified'] and r['light']==(c=='normal-plain') and r['dimmed']==(c=='normal-plain')
  assert '-fsdev' not in r['command'] and '-virtfs' not in r['command']
  serial=(E/f'{a}-{c}.serial.log').read_bytes();s=skin_text(serial.decode(errors='replace'))
  assert hashlib.sha256(serial).hexdigest()==r['serial_sha256']
  for bad in ['M12_AGENT_READY','M147_DIAGNOSTIC_TOOLS','zuno-m147-observer.service','Kernel panic','You are in emergency mode','Segmentation fault','segfault at','BUG: finalizing a layer','Out of memory: Killed process']:assert bad not in s,(a,c,bad)
  for marker in ['HEALTHY slot=A','FILE_ACTION kind=5 ok=1','M5_PORTAL_GRANTED file=welcome.txt readonly=1','FILE_READ opened=1','role=settings width=1024 height=768 maximized=1','role=settings width=800 height=680 maximized=0','reboot: Power down']:assert marker in s,(a,c,marker)
  assert s.count('AUTH_DENIED')==1 and s.count('AUTH_SUCCESS')==1
  assert 'SKIN_PUBLISH light='+('0' if c=='normal-flag' else '1')+' ok=1' in s
  assert 'ZUNO_INPUT_READY selected=0 layouts=6' in s
  for layout in [2,0]:assert 'ZUNO_INPUT_SELECTED id='+str(layout)+' saved=1' in s
  assert 'ZUNO_INPUT_SETTINGS_OPEN source=ui' in s
  assert 'ZUNO_M151_WALLPAPER_SAVE id='+('3' if c=='normal-flag' else '9')+' ok=1' in s
  report=load(E/f'{a}-{c}-report-audit.json');assert report['result']=='verified'
  state=load(E/f'{a}-{c}-state-audit.json');assert state['machine_id']==baseline['machine_id'] and state['shadow_sha256']==baseline['shadow_sha256']
  for n,v in baseline['user_tree'].items():assert state['user_tree'][n]==v
  assert state['user_tree']['m1410-normal-note.txt']['sha256']==hashlib.sha256(b'saved without test agent').hexdigest()
  for k in ['gpt-audit','slots-audit']:assert load(E/f'{a}-{c}-{k}.json')['result']=='verified'
  assert s.count('ZUNO_M148 SYSTEM_SNAPSHOT valid=1')==3
  assert 'ZUNO_M148 SYSTEM_SNAPSHOT valid=0' not in s
  cases[c]='verified ordinary System GUI, no observer'

 zero(E/f'{a}-normal-persistence-runtime.exit');r=load(E/f'{a}-normal-persistence.json');assert r['result']=='verified' and r['QA_protocol_bytes']==0 and r['cold_persistence'] and r['report_reopened']
 s=skin_text((E/f'{a}-normal-persistence.serial.log').read_text(errors='replace'));assert 'ZUNO_M103 LOADED light=1 wallpaper=1' in s and 'SKIN_PUBLISH light=1 ok=1' in s
 assert 'ZUNO_M5 RESTORE opened=1 grant=none' in s and 'FILE_READ opened=2' in s
 assert 'DOCUMENT_OPEN bytes=24' in s and 'ZUNO_M1410 REPORT_SAVED' not in s and 'M12_AGENT_READY' not in s
 assert s.count('ZUNO_M148 SYSTEM_SNAPSHOT valid=1')==3 and s.count('AUTH_DENIED')==1 and s.count('AUTH_SUCCESS')==1
 cases['normal-persistence']='verified cold reboot; old report and note reopened, no observer'
 c='normal-gallery-supported'
 for suffix in ['runtime','audit','grub-audit']:zero(E/f'{a}-{c}-{suffix}.exit')
 mini=load(E/f'{a}-{c}.json');assert mini['result']=='verified' and mini['all_ten_top_and_bottom_edge_selection'] and mini['old_gap_no_hidden_hit'] and mini['five_column_keyboard_navigation'] and mini['light_dark_gallery']
 assert '-fsdev' not in mini['command'] and '-virtfs' not in mini['command']
 serial=(E/f'{a}-{c}.serial.log').read_bytes();assert hashlib.sha256(serial).hexdigest()==mini['serial_sha256'];ms=serial.decode(errors='replace')
 for bad in ['M12_AGENT_READY','M147_DIAGNOSTIC_TOOLS','Kernel panic','Segmentation fault','BUG: finalizing a layer']:assert bad not in ms
 assert 'role=launcher width=1024 height=768' in ms and 'DOCUMENT_OPEN bytes=2' in ms and 'reboot: Power down' in ms
 state=load(E/f'{a}-{c}-state-audit.json');assert state['result']=='verified' and state['compose_note_hex']=='c3a9' and state['machine_id']==baseline['machine_id'] and state['shadow_sha256']==baseline['shadow_sha256']
 for suffix in ['gpt-audit','slots-audit']:assert load(E/f'{a}-{c}-{suffix}.json')['result']=='verified'
 cases[c]='verified actual 1024x768 layout/hits and English Compose after Indic round trip'
 for c in ['user','recovery','update','badboot','signature-rejected']:
  tag=c+('-r3' if c=='badboot' else '-r2') if a=='amd64' and c in ['update','badboot','signature-rejected'] else c
  zero(E/f'{a}-{tag}-runtime.exit');zero(E/f'{a}-{tag}-audit.exit');zero(E/f'{a}-{tag}-grub-audit.exit');r=load(E/f'{a}-{tag}.json');assert r['result']=='verified'
  log=(E/f'{a}-{tag}.serial.log').read_bytes();assert hashlib.sha256(log).hexdigest()==r['serial_sha256'];s=skin_text(log.decode(errors='replace'))
  for bad in ['Kernel panic','module verification failed','response 0x1203','M12_PRIVACY_FAILED','M146_COMMAND_FAILED','BUG: finalizing a layer','BUG: layer_list','Segmentation fault','segfault at','status=11/SEGV','code=dumped','general protection fault','Internal error: Oops','Out of memory: Killed process','dumped core','M12UserUnlockPassword','M12LoginPassword42','M12RecoveryFixtureOnly256bits-0123456789abcdef0123456789abcdef','wrong permissions on runtime directory','wrong ownership on runtime directory','Unix access mode must be 0700','warning: XDG_RUNTIME_DIR']:assert bad not in s,(a,c,bad)
  assert s.count('AUTH_DENIED')==(2 if c=='user' else 0)
  assert 'M147_DIAGNOSTIC_TOOLS_IN_RAM_SHARE_UNMOUNTED' in s
  if c!='signature-rejected':assert 'M1410_NORMAL_ROOT_WITH_EXTERNAL_QA_VERIFIED' in s
  nbus=5 if c=='user' else 2 if c in ['update','badboot'] else 1
  assert s.count('M146_BUS_POLICY_VERIFIED')==nbus,(a,c,nbus)
  assert s.count('M146_DISCOVERY_ALLOWED')==nbus and s.count('M146_TRUSTED_NOTIFICATION_CLOSE_VERIFIED')==nbus
  for uid in [993,996]:
   assert s.count('M146_OWNER_CLIENT_VERIFIED uid='+str(uid)+' ')==nbus,(a,c,uid)
   for label in ['replace','close-well-known','close-unique-owner']:
    assert s.count('M146_OWNER_DENIED '+label+' uid='+str(uid))==nbus,(a,c,label,uid)

  for label in ['notification-extra-member','monitor','activation-environment','reload','own-name']:
   assert s.count('M146_BUS_DENIED '+label)==nbus,(a,c,label)

  assert 'ZUNO_M144 TEARDOWN_COMPLETE' in s
  assert 'CONFIRM_MARKED slot=A direct_dbus=1' in s
  if c!='signature-rejected':
   for marker in ['M143_RUNTIME_MODE_VERIFIED','M14_NORMAL_SLOT_INTEGRATION_VERIFIED','M14_UPDATER_IDLE_NO_DAEMON','AUTH_SUCCESS','M144_PRIVATE_PLUGIN_MAPPED','M145_GUARD_NO_RESIDENT_PID']:assert marker in s,(a,c,marker)
  if c=='update':assert 'CONFIRM_MARKED slot=B direct_dbus=1' in s and 'INSTALL_WORKER_COMPLETE verified_exit=0' in s
  if c=='badboot':assert 'CONFIRM_MARKED slot=B' not in s and 'M142_MISSING_REFUSED' in s and 'STAGE_INTERRUPTED reboot_allowed=0' in s
  if c=='signature-rejected':assert 'signature verification failed:' in s.lower() and 'GRUB_SELECT slot=B' not in s and 'INSTALL_WORKER_FAILED' in s
  if c=='user':
   for marker in ['M143_ISOLATION_VERIFIED','M143_CONNECT_ALLOWED','M143_CONNECT_DENIED','M143_DIRECTORY_DENIED','M143_SESSION_RESTART_VERIFIED','M143_MISSING_ENDPOINT_RECOVERED','FILE_READ opened=1','M5_PORTAL_GRANTED file=welcome.txt readonly=1','RESTORE opened=1 grant=none']:assert marker in s,(a,marker)
   assert s.count('M143_ISOLATION_VERIFIED')==6 and s.count('M143_CONNECT_ALLOWED')==6 and s.count('M143_CONNECT_DENIED')==18 and s.count('M143_DIRECTORY_DENIED')==24
   for marker in ['M144_QUICK_RESTART_DONE','M144_LOCKED_RESTART_DONE','AUTH_DENIED','ZUNO_M144 CLOSE_FADE_STARTED']:assert marker in s
   reaped=list(map(int,re.findall(r'PENDING_FADES_REAPED count=(\d+)',s)));assert reaped and max(reaped)>=1,(a,reaped)
   assert s.count('ZUNO_M144 TEARDOWN_COMPLETE')>=8 and s.count('AUTH_SUCCESS')==3
   for marker in ['M145_UNLOCKED_STOP_START_VERIFIED','M145_LOCKED_STOP_START_VERIFIED','M145_UNPRIVILEGED_GUARD_STOP_DENIED','M145_INTENTIONAL_SIGKILL_CLEANUP_VERIFIED','M145_LOCKED_CRASH_START_VERIFIED']:assert marker in s
   assert s.count('M145_DISPOSABLE_RUNTIME_REMOVED')==3
   assert 'M145_COMMAND_FAILED' not in s and 'M144_COMMAND_FAILED' not in s
   # The captured guest helper asserts Result=signal and ExecMainStatus=9
   # before its intentional-kill marker; journal console verbosity is not proof.
   endpoints=re.findall(r'M143_SOCKET_INODE (\d+:\d+) app_pid=(\d+)',s);assert len(endpoints)==6 and len({x[0] for x in endpoints[:4]})==4 and endpoints[3][0]==endpoints[4][0] and len({x[1] for x in endpoints})==6
   assert 'Failed at step NAMESPACE' in s or 'Failed to set up mount namespacing' in s
  report=load(E/f'{a}-{tag}-report-audit.json');assert report['result']=='verified'
  state=load(E/f'{a}-{tag}-state-audit.json');assert state['machine_id']==baseline['machine_id'] and state['shadow_sha256']==baseline['shadow_sha256']
  for n,v in baseline['user_tree'].items():assert state['user_tree'][n]==v,(a,c,n)
  for k in ['gpt-audit','slots-audit']:assert load(E/f'{a}-{tag}-{k}.json')['result']=='verified'
  assert s.count('ZUNO_M148 SYSTEM_SNAPSHOT valid=1')==2 and 'ZUNO_M148 SYSTEM_SNAPSHOT valid=0' not in s
  for marker in ['M1410_CONTROLS_BOUNDARY_VERIFIED','M1410_CONTROLS_APP_FS_DENIED','M1410_CONTROLS_ROOT_PEER_DENIED','M1410_CONTROLS_NO_IDLE_DAEMON']:assert marker in s,(a,c,marker)
  cases[c]='verified'
 s=(E/f'{a}-user.serial.log').read_text(errors='replace');t=list(map(int,re.findall(r'MemTotal:\s+(\d+) kB',s)));v=list(map(int,re.findall(r'MemAvailable:\s+(\d+) kB',s)));assert len(t)==len(v)==3
 ram=[(x-y)/1024 for x,y in zip(t,v)];cpu=[list(map(int,x.split())) for x in re.findall(r'\bcpu\s+((?:\d+\s+){3,}\d+)',s)];assert len(cpu)==12;quiet=[]
 for x,y in zip(cpu[::2],cpu[1::2]):
  d=[b-a for a,b in zip(x[:8],y[:8])];n=sum(d);assert n>0;quiet.append(100*(n-d[3]-d[4])/n)
 assert statistics.median(ram)<=old['results'][a]['idle_median_mib']+16 and max(quiet)<=3,(a,ram,quiet)
 growth=(D/'root-v1.squashfs').stat().st_size-old['results'][a]['root_bytes'];assert growth<=4*1024**2+256*1024
 results[a]={'profile':f'm151-r6-{a}','cases':cases,'instrumented_idle_ram_mib':ram,'idle_median_mib':statistics.median(ram),'quiet_cpu_percent':quiet,'root_bytes':(D/'root-v1.squashfs').stat().st_size,'root_growth_from_M14_10_bytes':growth,'module_bytes':q['bytes'],'module_sha256':q['sha256'],'kernel':'7.3.4-zuno-m12','input_module':module,'no_new_idle_daemon':True,'resource_scope':'explicitly diagnostic, observer in RAM; no uninstrumented clean-boot RAM claim'}
for p,h in load(E/'audit-inputs-ack-r3.json').items():assert hashlib.sha256(Path(p).read_bytes()).hexdigest()==h,p
for p,h in load(E/'audit-inputs-pointer-r2.json').items():assert hashlib.sha256(Path(p).read_bytes()).hexdigest()==h,p
for p,h in load(E/'audit-inputs-supported-r2.json').items():assert hashlib.sha256(Path(p).read_bytes()).hexdigest()==h,p
for p,h in load(E/'audit-inputs-supported-r1.json').items():assert hashlib.sha256(Path(p).read_bytes()).hexdigest()==h,p
for p,h in load(E/'audit-inputs-preruntime-r3.json').items():assert hashlib.sha256(Path(p).read_bytes()).hexdigest()==h,p
for p,h in load(E/'audit-inputs-preruntime-r2.json').items():assert hashlib.sha256(Path(p).read_bytes()).hexdigest()==h,p
for p,h in load(E/'audit-inputs.json').items():assert hashlib.sha256(Path(p).read_bytes()).hexdigest()==h,p
for p,h in load(E/'audit-inputs-controller2.json').items():assert hashlib.sha256(Path(p).read_bytes()).hexdigest()==h,p
for p,h in load(E/'runtime-inputs.json').items():assert hashlib.sha256(Path(p).read_bytes()).hexdigest()==h,p
changed_sources={'hardware-native/desktop.cpp','hardware-native/session.cpp','hardware-native/notifications.cpp','hardware-native/notifications.hpp'}
proof=load(E/'production-source-provenance.json');assert proof['result']=='verified'
for p,h in proof['unchanged'].items():assert hashlib.sha256(Path(p).read_bytes()).hexdigest()==h,p
for p,h in proof['intentional_changes'].items():assert hashlib.sha256(Path(p).read_bytes()).hexdigest()==h,p
assert load(E/'root-separation-audit.json')['result']=='verified'
for n in ['skin-verification','native-elf-audit','compiled-source-provenance','artifact-readback','visual-review']:assert load(E/(n+'.json'))['result']=='verified'
for p,h in load(E/'visual-review.json')['images'].items():assert hashlib.sha256(Path(p).read_bytes()).hexdigest()==h
zero(E/'compiler-container-check.exit');assert load(E/'compiler-shutdown.json')['root_remounted_read_only'];assert load(E/'compiler-loop-final.json')['result']=='unchanged defaults verified'
(E/'verified-results.json').write_text(json.dumps({'status':'M15.1 polished native skins verified','date':datetime.datetime.now().astimezone().isoformat(),'results':results,'production_release_approved':False,'physical_ARM64':'pending','physical_ThinkPad_M14':'pending','USB':'unchanged','scope':'Integrated native desktop skins, supplied wallpaper library, compact input menu/System Settings languages, private preferences and existing System/QA/update/resource regression coverage; eighteen QEMU workflows.','limits':['No new production release or hardware qualification','No new Windows/macOS or suspend qualification','Diagnostic observer/probes exist only in external test boot artifacts; manual hardware diagnostics remain in normal root','Service and guard lifetimes are not full PAM/login-manager lifecycle compliance','Existing per-connection notification ownership is retained and reverified; no general same-UID isolation or traffic-confidentiality claim','Production trust and fully ordinary A-side installation qualification remain pending'],'evidence_sha256':refs},indent=2)+'\n');print('M147_ACCEPTANCE_PASS')
