from pathlib import Path
import json,hashlib
E=Path('evidence/a3.2-r2')
def read(n):return json.loads((E/n).read_text())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
for a in ['arm64','amd64']:
 for mode in ['cut','retry','normal','cold']:assert read(a+'-'+mode+'-runtime.json')['result']=='verified'
 for c in ['installed','normal']:
  s=read(a+'-'+c+'-state.json');assert s['result']=='verified' and s['matching_private_header_metadata'] and s['LUKS_keyslots']==2
  env=dict(l.split('=',1) for l in (E/(a+'-'+c+'-grubenv.txt')).read_text().splitlines());assert env['A_OK']=='1' and env['A_TRY']=='0'
 assert read(a+'-checkpoint-state.json')['result']=='verified'
 assert read(a+'-installed-state.json')['machine_id']!=json.loads(Path('evidence/a2.4-r3',a+'-installed-state.json').read_text())['machine_id']
 assert read(a+'-frontend-conflicts.json')['result']=='verified'
 assert len(read('package-verification.json')[a]['negative_cases'])==5
 for label in ['native-build','hd2-publication-probe']:
  log=(E/(a+'-'+label+'.log')).read_text();assert ('10 passed' if label=='native-build' else '4 passed') in log
 assert read(a+'-frontend-pty-core.json')['result']=='verified'
assert read('artifact-verification.json')['result']=='verified'
assert read('tool-audit.json')['result']=='verified'
assert all(v['PIE_RELRO_NOW_NX'] for v in read('tool-audit.json')['tools'].values())
assert read('image-identity.json')['result']=='verified'
assert read('compiler-final-clean.json')['root_readonly_e2fsck_exit']==0
assert 'No errors were found' in (E/'compiler-container-check.txt').read_text()
docs=['docs/A3.2-results.txt','docs/A3.2-operator-guide.txt','docs/A3.2-reproduction.txt','docs/A3.2-plan.txt','docs/A3.2-remaining-matrix.txt','docs/A3-plan.txt','docs/Release-Readiness-Checklist.txt','docs/milestones.md','README.md','AGENTS.md']
out={'status':'verified bounded A3.2 installer packaging and atomic publication','date':'2026-11-20','architectures':['arm64','amd64'],'runtime_matrix':{a:{m:read(a+'-'+m+'-runtime.json') for m in ['cut','retry','normal','cold']} for a in ['arm64','amd64']},'scope':'Two paused snapshots and one actual late QEMU power cut per ABI, stale-destination refusal and fresh retry, ordinary/cold keyboard desktop tests. Not physical cache power-loss durability or exhaustive update/rollback timing.','product_change':'C++ frontend conflict preflight; Rust private partial and held-inode exclusive publication. Desktop root unchanged.','unsigned_engineering_inventory':True,'physical_ARM64':'pending','current_build_ThinkPad':'pending','USB':'unchanged','Alpha_Beta_approved':False,'full_A3_install_update_recovery_gate_closed':False,'open_gates':['broader interrupted update/rollback/recovery matrix','production signing/trust/custody','A2 sleep/authorization','pointer/input reliability','hardware qualification','Alpha/Beta admission'],'document_sha256':{p:sha(Path(p)) for p in docs},'evidence_sha256':{str(p):sha(p) for p in E.glob('*.json') if p.name not in ['verified-results.json','publication-verification.json']}}
p=E/'verified-results.json';assert not p.exists();p.write_text(json.dumps(out,indent=2)+'\n');print('A32_BOUNDED_CHECKPOINT_VERIFIED')
