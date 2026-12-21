from pathlib import Path
import json,hashlib,subprocess
E=Path('evidence/a3.2-ab-r1')
def r(n):return json.loads((E/n).read_text())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
observed={};artifacts={};footprint={}
for a in ['arm64','amd64']:
 assert r(a+'-runtime-verification.json')['result']=='verified'
 assert r(a+'-runtime-verification.json')['boot_attempts']==10 and r(a+'-runtime-verification.json')['healthy_boots']==9
 src=json.loads(Path('evidence/a3.2-cleanup-r1',a+'-normal-state.json').read_text());envs={}
 for c in ['control','update','badhealth']:
  q=r(a+'-'+c+'-runtime.json');assert q['result']=='verified' and q['clean_shutdown'] and q['secrets_not_logged']
  st=r(a+'-'+c+'-state.json');assert st['result']=='verified' and st['matching_private_header_metadata'] and st['internal_completion_marker_matches_identity'] and st['read_only'] and st['LUKS_keyslots']==2 and all(st['credentials'].values())
  assert st['machine_id']==src['machine_id'] and st['shadow_sha256']==src['shadow_sha256'] and st['user_tree']==src['user_tree'] and st['app_tree']==src['app_tree']
  env=dict(x.split('=',1) for x in (E/(a+'-'+c+'-grubenv.txt')).read_text().splitlines());assert env['A_OK']=='1' and env['A_TRY']=='0';envs[c]=env
 assert envs['update']['B_OK']=='1' and envs['update']['B_TRY']=='0' and envs['update']['ORDER'].split()==['A','B']
 assert envs['badhealth']['B_TRY']=='1'
 p=r(a+'-payloads.json');assert p['result']=='verified source/package delta and development signature' and not p['shipping_root_modified'] and p['default_shipping_growth_bytes']==p['new_default_resident_services']==0 and p['QA_observer_service']==1
 for v in ['v1','v2','badhealth']:
  assert p['roots'][v]['native_binaries_unchanged']
  assert (p['roots'][v]['builtin_verify_exit']!=0)==(v=='badhealth')
 assert r(a+'-artifact-verification.json')['result']=='verified';artifacts[a]=r(a+'-artifact-verification.json');footprint[a]={'default_root_growth_bytes':0,'new_default_resident_services':0,'QA_root_growth_bytes':p['QA_v1_growth_bytes'],'QA_observer_services':1}
 observed[a]={'runtime':r(a+'-runtime-verification.json')['cases'],'grubenv':envs,'source_identity_and_user_tree_preserved':True}
assert r('image-identity.json')['result']=='verified' and len(r('image-identity.json')['cases'])==6 and r('image-identity.json')['slot_A_unchanged_through_updates'] and r('image-identity.json')['GPT_identity_preserved']
assert r('compiler-final-clean.json')['loops_detached'] and r('compiler-final-clean.json')['SDK_mounts_absent'] and r('compiler-final-clean.json')['root_readonly'] and 'No errors were found' in (E/'compiler-container-check.txt').read_text()
assert r('visual-inspection.json')['result']=='verified'
(E/'artifact-verification.json').write_text(json.dumps({'result':'verified','architectures':artifacts,'distinct_full_image_reads':6},indent=2)+'\n');(E/'footprint.json').write_text(json.dumps(footprint,indent=2)+'\n')
p=Path('docs/A3.2-ab-results.txt');s=p.read_text();assert 'STATUS: IN PROGRESS' in s;s=s.replace('STATUS: IN PROGRESS; no acceptance until verified-results.json.','STATUS: VERIFIED bounded checkpoint; evidence/a3.2-ab-r1/verified-results.json.\nSix QEMU case workflows / twenty boot attempts (eighteen healthy, two intentional\nhealth failures), six read-only state audits, six slot/GPT checks and six full\nimage readbacks passed.');s+='\nObserved final boot-state controls and footprint:\n'
for a in ['arm64','amd64']:s+=a+': '+json.dumps({'grubenv':observed[a]['grubenv'],'footprint':footprint[a]},sort_keys=True)+'\n'
s+='\nSource provenance: uncommitted checkpoint snapshot; repository HEAD '+subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip()+'. Source hashes/archive identify actual test bytes.\n';p.write_text(s)
p=Path('docs/A3.2-ab-plan.txt');p.write_text(p.read_text().replace('(in progress)','(bounded controls verified)'))
text='''

A3.2-ab current-account update/rollback controls — 22 November 2026
Verified six QEMU case workflows across x86-64/ARM64, twenty boot attempts:
eighteen healthy plus two intentional candidate-health failures. Signed A->B,
cold B, operator RAUC-CLI rollback B->A/cold A, and real failed-builtin B health ->
automatic GRUB fallback A/cold A pass with account/shadow/full user-tree content,
mode and ownership preserved. Six read-only key/header/state/fsck audits, six
slot/GPT checks and six whole-image reads pass. Full slot A unchanged from QA
control; B payload matches good or intentionally bad signed root. Root/kernel/
native binaries unchanged except QA observer/unit and version/bad manifest data;
default shipping roots/services unchanged. QA root delta recorded separately.
Development trust and fixed-command observer only; no new end-user update/rollback
GUI, new provisioning run, interruption, hardware or production trust claim.
HD2 build/a32ab-r1-*; evidence/a3.2-ab-r1/verified-results.json; local publication
releases/A3.2-ab. Preserve all roots, signed bundles, case images, original source
and private backup paths. Do not promote badhealth fixtures. Private credentials/
headers/keys excluded. Google Drive remains closed; USB unchanged. Next proposed
candidate-specific interrupted update/rollback matrix; A3.3 trust/custody, A2
sleep/input/authorization, current ThinkPad/physical ARM64 and Alpha/Beta remain
open; full A3 not closed. Attached document milestone claims remain ignored.
'''
for name in ['AGENTS.md','README.md','docs/milestones.md','docs/Release-Readiness-Checklist.txt','docs/A3-plan.txt','docs/A3.2-remaining-matrix.txt']:
 p=Path(name);assert 'A3.2-ab current-account update/rollback controls —' not in p.read_text();p.write_text(p.read_text()+text)
docs=['AGENTS.md','README.md','docs/milestones.md','docs/Release-Readiness-Checklist.txt','docs/A3-plan.txt','docs/A3.2-remaining-matrix.txt']+['docs/A3.2-ab-'+n+'.txt' for n in ['results','plan','operator-guide','reproduction']]
sources=list(Path('scripts').glob('*a32ab*'))+list(Path('tests/a32ab-r1').glob('*'));(E/'source-identity.json').write_text(json.dumps({'repository_HEAD':subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip(),'snapshot_is_uncommitted':True,'source_sha256':{str(p):sha(p) for p in sources if p.is_file()}},indent=2)+'\n')
p=E/'verified-results.json';assert not p.exists();p.write_text(json.dumps({'status':'verified bounded A3.2-ab current-account update rollback controls','date':'2026-11-22','architectures':['arm64','amd64'],'observed':observed,'QEMU_case_workflows':6,'boot_attempts':20,'healthy_boots':18,'intentional_health_failures':2,'read_only_state_audits':6,'slot_GPT_checks':6,'whole_image_readbacks':6,'interruption_tested':False,'operator_rollback_interface':'existing privileged RAUC CLI via QA observer; no GUI feature','production_trust':False,'Alpha_Beta_approved':False,'full_A3_gate_closed':False,'physical_ARM64':'pending','current_ThinkPad':'pending','USB':'unchanged','default_root_growth_bytes':0,'document_sha256':{n:sha(Path(n)) for n in docs},'evidence_sha256':{str(s):sha(s) for s in E.glob('*.json') if s.name not in ['verified-results.json','publication-verification.json']}},indent=2)+'\n');print('AB_BOUNDED_CONTROLS_VERIFIED')
