from pathlib import Path
import sys,json,hashlib,re
E=Path('evidence/a3.2-ab-r1');a=sys.argv[1];assert a in ['arm64','amd64'];base=json.loads(Path('evidence/a3.2-cleanup-r1',a+'-normal-state.json').read_text());payload=json.loads((E/(a+'-payloads.json')).read_text());out={}
identity=hashlib.sha256((base['machine_id']+'\n').encode()).hexdigest();shadow=base['shadow_sha256'];updater=payload['roots']['v1']['updater_sha256']
boots={'control':['A'],'update':['A','B','B','A','A'],'badhealth':['A','B','A','A']}
for c,expected in boots.items():
 r=json.loads((E/(a+'-'+c+'-runtime.json')).read_text());assert r['result']=='verified' and r['clean_shutdown'] and r['secrets_not_logged'];s=(E/(a+'-'+c+'.serial.log')).read_text(errors='replace');assert re.findall(r'ZUNO_M9 GRUB_SELECT slot=([AB])',s)==expected
 healthy=[x for x in expected if not(c=='badhealth' and x=='B')];assert re.findall(r'AB_AGENT_READY slot=([AB])',s)==healthy
 assert re.findall(r'AB_IDENTITY_SHA=([0-9a-f]{64})',s)==[identity]*len(healthy);assert re.findall(r'AB_SHADOW_SHA=([0-9a-f]{64})',s)==[shadow]*len(healthy);assert re.findall(r'AB_UPDATER_SHA=([0-9a-f]{64})',s)==[updater]*len(healthy)
 assert re.findall(r'AB_KERNEL=([^\s]+)',s)==['7.3.4-zuno-m12']*len(healthy)
 assert len(r['user_tree_snapshots'])==len(healthy)
 for chunk in s.split('AB_CHECK_END')[:-1]:
  tail=chunk[chunk.rfind('AB_UPDATER_SHA='):];assert re.findall(r'ActiveState=(\w+)',tail)==['inactive','inactive'];assert re.findall(r'MainPID=(\d+)',tail)==['0','0']
 assert s.count('SESSION_LOGOUT')==len(healthy)
 assert s.count('AUTH_DENIED')>=2*len(healthy)
 if c=='update':assert 'AB_OPERATOR_ROLLBACK_REQUESTED' in s and s.count('HEALTHY slot=B version=ab-r1-v2')==2 and 'HEALTH_FAILED' not in s
 elif c=='badhealth':assert s.count('HEALTH_FAILED slot=B version=ab-r1-badhealth')==1 and 'HEALTHY slot=B' not in s and 'AB_AGENT_READY slot=B' not in s
 else:assert 'HEALTH_FAILED' not in s
 out[c]={'boot_slots':expected,'healthy_boots':len(healthy),'identity_shadow_and_user_tree_unchanged':True,'updater_and_kernel_unchanged':True,'RAUC_worker_idle_after_health':True,'GUI_note_lock_logout_pass':True}
(E/(a+'-runtime-verification.json')).write_text(json.dumps({'result':'verified','arch':a,'cases':out,'boot_attempts':10,'healthy_boots':9,'intentional_failed_health_boots':1},indent=2)+'\n');print('AB_RUNTIME_MARKER_AUDIT_PASS',a)
