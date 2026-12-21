from pathlib import Path
import sys,json,hashlib,re
E=Path('evidence/a3.2-abtrial-r1');a=sys.argv[1];assert a in ['arm64','amd64'];src=json.loads(Path('evidence/a3.2-cleanup-r1',a+'-normal-state.json').read_text());identity=hashlib.sha256((src['machine_id']+'\n').encode()).hexdigest();shadow=src['shadow_sha256'];old=json.loads(Path('evidence/a3.2-ab-r1',a+'-payloads.json').read_text());updater=json.loads((E/(a+'-updater-qualification.json')).read_text())['sha256'];rows={};base=None
for c,boots in [('cut',['A']),('resume',['A','B','B','A','A'])]:
 r=json.loads((E/(a+'-'+c+'-runtime.json')).read_text());assert r['result']=='verified' and r['secrets_not_logged'];s=(E/(a+'-'+c+'.serial.log')).read_text(errors='replace');assert re.findall(r'ZUNO_M9 GRUB_SELECT slot=([AB])',s)==(boots+['B'] if c=='cut' else boots)
 assert re.findall(r'AB_AGENT_READY slot=([AB])',s)==boots;assert re.findall(r'AB_IDENTITY_SHA=([0-9a-f]{64})',s)==[identity]*len(boots);assert re.findall(r'AB_SHADOW_SHA=([0-9a-f]{64})',s)==[shadow]*len(boots);assert re.findall(r'AB_UPDATER_SHA=([0-9a-f]{64})',s)==[updater]*len(boots);assert re.findall(r'AB_KERNEL=([^\s]+)',s)==['7.3.4-zuno-m12']*len(boots)
 assert s.count('SESSION_LOGOUT')==len(boots) and s.count('AUTH_DENIED')>=2*len(boots);assert len(r['user_tree_snapshots'])==len(boots)
 for tree in r['user_tree_snapshots'].values():
  if base is None:base=tree
  assert tree==base
 for chunk in s.split('AB_CHECK_END')[:-1]:
  tail=chunk[chunk.rfind('AB_UPDATER_SHA='):];assert re.findall(r'ActiveState=(\w+)',tail)==['inactive','inactive'];assert re.findall(r'MainPID=(\d+)',tail)==['0','0']
 if c=='cut':
  assert r['actual_VM_stop'] and not r['clean_shutdown'] and r['QA_sync_before_stop'] and not r['test_fdatasync_before_stop']
  assert s.count('M12_BOOT_TRIAL slot=B try=1')==1 and 'M12_BOOT_TRIAL slot=B try=0' in s and s.count('STAGE_COMPLETE inactive_ready=1')==1
  assert 'CONFIRM_MARKED slot=B' not in s and 'HEALTHY slot=B' not in s and 'reboot: Power down' not in s
  assert r['unlock_prompts']==2
 else:
  assert r['clean_shutdown'] and not r['actual_VM_stop']
  assert s.count('STAGE_COMPLETE inactive_ready=1')==1 and s.count('ABROLLBACK_SELECTED_SYNCED_HOLD')==1 and 'HEALTH_FAILED' not in s
  assert s.count('HEALTHY slot=B version=ab-r1-v2')==2 and s.count('HEALTHY slot=A version=v1')==3
  assert s.index('HEALTHY slot=A')<s.index('STAGE_BEGIN')<s.index('HEALTHY slot=B')
 rows[c]={'boot_slots':boots,'healthy_starts':len(boots),'identity_shadow_and_user_tree_preserved':True,'fixed_updater_and_unchanged_kernel_verified':True,'RAUC_worker_idle_at_checks':True,'GUI_note_lock_logout_pass':True}
(E/(a+'-runtime-verification.json')).write_text(json.dumps({'result':'verified','arch':a,'cases':rows,'actual_VM_stops':1,'healthy_starts':6,'unconfirmed_B_boot_attempts':1,'automatic_fallback_A_before_new_update':True,'physical_power_loss':False},indent=2)+'\n');print('ABCUT_RUNTIME_AUDIT_PASS',a)
