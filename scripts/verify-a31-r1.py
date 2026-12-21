from pathlib import Path
import json,hashlib,stat
E=Path('evidence/a3.1-r1')
def read(p):return json.loads(p.read_text())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
pre=read(E/'before-recovery-boot-payload-integrity.json');post=read(E/'final-payload-integrity.json');gpt=read(E/'gpt-verification.json');assert all(v['result']=='verified' for v in [pre,post,gpt]);cases={}
credentials=read(Path('config/a24-credentials.local.json'))
for a in ['arm64','amd64']:
 manifest=read(E/(a+'-recovery-manifest.json'));restoration=read((Path('evidence/a3.1-r2') if a=='amd64' else E)/(a+'-header-restoration.json'));assert restoration['wrong_install_backup_refused_before_write'] and restoration['wrong_backup_header_unchanged'] and restoration['backup_sha256']==manifest['backup_sha256']
 assert read(E/(a+'-fault-injection.json'))['bytes_zeroed']==manifest['backup_bytes']
 for mode in ['wrong-keys','damaged','recovery','cold']:
  where=Path('evidence/a3.1-r2') if a=='amd64' and mode in ['recovery','cold'] else E
  controller=Path('scripts/run-a31-r2.py') if where!=E else Path('scripts/run-a31-r1.py')
  r=read(where/(a+'-'+mode+'-runtime.json'));log=where/(a+'-'+mode+'.serial.log');s=log.read_text(errors='replace');assert r['result']=='verified' and r['serial_sha256']==sha(log) and r['controller_sha256']==sha(controller)
  assert all(v not in s for c in credentials.values() for v in c.values());assert 'reboot: Power down' in s
  if mode in ['wrong-keys','damaged']:
   assert 'M12_UNLOCK_FAILED_NO_DESKTOP' in s and 'GREETER_FRAME' not in s and 'M12_BOOT_TRIAL slot=A try=1' not in s
  else:
   assert 'DOCUMENT_OPEN bytes=16' in s and 'ZUNO_M9 HEALTHY slot=A' in s and 'CLEANUP_DELEGATED_SHUTDOWN' in s and 'ZUNO_M5 FILE_READ opened=' not in s
   for bad in ['HEALTH_FAILED','CLEANUP_FAILED','SESSION_END clean=0','BUG:','status=11/SEGV','A22_AGENT_READY']:assert bad not in s
  cases[a+'-'+mode]={'result':'verified','evidence':str(where/(a+'-'+mode+'-runtime.json')),'serial_sha256':r['serial_sha256']}
 for case in ['wrong-keys','recovered']:
  r=read(E/(a+'-'+case+'-state.json'));base=read(Path('evidence/a2.4-r3',a+'-normal-state.json'));assert r['result']=='verified' and r['user_tree']==base['user_tree'] and r['app_tree']==base['app_tree'] and r['app_open_counter']==5
  for key in ['machine_id','shadow_sha256','LUKS_uuid']:assert r[key]==base[key]
  assert r['LUKS_keyslots']==2 and all(r['credentials'].values())
 for case in ['wrong-keys','damaged','recovered']:
  env=dict(line.split('=',1) for line in (E/(a+'-'+case+'-grubenv.txt')).read_text().splitlines() if '=' in line);assert env['ORDER']=='A B' and env['A_OK']=='1' and env['A_TRY']=='0'
  p=(Path('build/a31-r2-amd64/recovered.img') if a=='amd64' and case=='recovered' else Path('build/a31-r1-'+a)/(case+'.img'));assert stat.S_IMODE(p.stat().st_mode)==0o444
 assert read(E/(a+'-damaged-state.json'))['both_intended_keys_cannot_open_headerless_volume']
 assert stat.S_IMODE(Path(manifest['source']).stat().st_mode)==0o444 and stat.S_IMODE(Path(manifest['backup']).stat().st_mode)==0o600
assert read(Path('evidence/a3.1-r2/before-recovery-boot-payload-integrity.json'))['result']=='verified'
assert read(E/'compiler-final-clean.json')['loops_detached'] and read(E/'compiler-qcow-check.json')['exit_code']==0
out={'result':'verified bounded A3.1 image recovery qualification','cases':cases,'runtime_workflows':8,'x86_positive_UI_scope':'keyboard navigation; initial pointer acknowledgement observation remains open; R1 x86 GUI pilot unaccepted','restored_and_wrong_key_data_audits':4,'headerless_state_checks':2,'product_root_growth_bytes':0,'new_packages_or_services':0,'physical_ARM64':'pending','current_build_ThinkPad':'pending','USB':'unchanged','A2_sleep_authorization_gate':'open','production_trust':'open','Alpha_Beta_approved':False,'recovery_environment':'retained ARM64 Linux compiler; both target architectures booted separately in QEMU','scope':'regular-image copies, exact matching backups and locally trusted bindings; not a production-signed or hardware recovery environment'}
(E/'artifact-verification.json').write_text(json.dumps(out,indent=2)+'\n');print('A31_ALL_FINAL_GATES_PASS')
