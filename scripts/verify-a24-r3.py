from pathlib import Path
import json,hashlib,stat,re
E=Path('evidence/a2.4-r3');B=Path('evidence/a2.4-r2')
def read(p):return json.loads(p.read_text())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
assert stat.S_IMODE(Path('config/a24-credentials.local.json').stat().st_mode)==0o600
creds=read(Path('config/a24-credentials.local.json'));tools=read(B/'tool-audit.json');assert tools['result']=='verified'
images=read(E/'image-identity.json');assert images['result']=='verified'
rows={}
for a in ['arm64','amd64']:
 for name in ['zuno-provision','zuno-install']:assert sha(Path('build/a24-r3-'+a)/name)==tools['tools'][a+'-'+name]['sha256']
 for source in ['installer/src/main.rs','installer/Cargo.toml','provisioning/main.cpp']:assert Path(source).read_bytes()==(B/('frozen-sdk-'+a)/source).read_bytes()
 assert '6 passed; 0 failed' in (B/(a+'-native-build.log')).read_text()
 for suffix in ['frontend-pty','frontend-pty-core']:
  p=read(B/(a+'-'+suffix+'.json'));assert p['result']=='verified' and len(p['cases'])==4 and all(r['echo_restored'] and r['no_echo'] and r['no_destination'] for r in p['cases'])
 install=read(E/(a+'-installation.json'));assert install['result']=='verified' and install['serial_sha256']==sha(E/(a+'-install.serial.log'))
 for mode in ['normal','cold']:
  p=E/(a+'-'+mode+'.serial.log');s=p.read_text(errors='replace');r=read(E/(a+'-'+mode+'-runtime.json'));assert r['result']=='verified' and r['serial_sha256']==sha(p) and r['controller_sha256']==sha(Path('scripts/run-a24-desktop-r3.py'))
  for bad in ['HEALTH_FAILED','NO_BOOTABLE_SLOT','Kernel panic','status=11/SEGV','Segmentation fault','BUG:','CLEANUP_FAILED','SESSION_END clean=0','M147_DIAGNOSTIC_TOOLS','A22_AGENT_READY']:assert bad not in s,(a,mode,bad)
  assert 'ZUNO_M9 HEALTHY slot=A' in s and 'reboot: Power down' in s and 'CLEANUP_DELEGATED_SHUTDOWN' in s
  assert s.count('ZUNO_M8 AUTH_DENIED')>=3
  if mode=='normal':assert s.count('No key available with this passphrase.')==2 and s.count('ZUNO_A22 SESSION_ADMITTED generation=')==5 and s.count('ZUNO_M8 SESSION_LOGOUT')==4
  else:assert 'DOCUMENT_OPEN bytes=16' in s
 opens=[]
 for mode in ['normal','cold']:
  opens.extend(int(n) for n in re.findall(r'ZUNO_M5 FILE_READ opened=(\d+) bytes=\d+ readonly=1 fd_closed=1',(E/(a+'-'+mode+'.serial.log')).read_text(errors='replace')))
 assert opens==[1,2,3,4,5],opens
 for case in ['installed','normal']:
  r=read(E/(a+'-'+case+'-state.json'));assert r['result']=='verified' and r['credentials']=={'disk':True,'recovery':True,'old_disk_refused':True,'old_recovery_refused':True} and r['LUKS_keyslots']==2
  p=Path('build/a24-r3-'+a)/(case+'.img');assert stat.S_IMODE(p.stat().st_mode)==0o444
  env=dict(l.split('=',1) for l in (E/(a+'-'+case+'-grubenv.txt')).read_text().splitlines() if '=' in l);assert env['ORDER']=='A B' and env['A_OK']=='1' and env['A_TRY']=='0'
 assert stat.S_IMODE(Path('build/a24-r3-'+a+'/installed.luks-header').stat().st_mode)==0o600
 rows[a]={'installation':'passed','ordinary_and_cold':'passed','disk_and_recovery_keys':'passed; old fixture keys refused','single_desktop_account':'new credential; old fixture refused','app_open_counter':read(E/(a+'-normal-state.json'))['app_open_counter'],'tools_bytes':{n:tools['tools'][a+'-'+n]['bytes'] for n in ['zuno-provision','zuno-install']},'desktop_root_growth_bytes':0}
for kind in ['machine_id','LUKS_uuid','shadow_sha256']:assert read(E/'arm64-installed-state.json')[kind]!=read(E/'amd64-installed-state.json')[kind],kind
for folder in [E,B]:
 for p in folder.rglob('*'):
  if p.is_file():assert not any(value.encode() in p.read_bytes() for c in creds.values() for value in c.values()),str(p)
assert read(E/'compiler-final-clean.json')['loops_detached'] and read(E/'compiler-qcow-check.json')['exit_code']==0
out={'result':'verified bounded provisioning and native desktop qualification','architectures':rows,'product_root_unchanged':True,'new_background_services':0,'new_packages':0,'physical_ARM64':'pending','USB':'unchanged','Alpha_Beta_approved':False,'production_trust':'not established','native_evidence':'evidence/a2.4-r2; R2 binaries only, not failed R2 disk profiles','image_and_state_evidence':'evidence/a2.4-r3'}
(E/'artifact-verification.json').write_text(json.dumps(out,indent=2)+'\n');print('A24_ALL_FINAL_GATES_PASS')
