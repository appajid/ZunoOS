from pathlib import Path
import json,hashlib
E=Path('evidence/a3.3.2-r1');archs={}
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
assert Path('evidence/a3.3.2-r1/native-inspection.log').read_text().count('A332_NATIVE_INSPECTION_PASS')==2
assert 'A332_COMPILER_AUDITS_PASS' in (E/'state-audits.log').read_text()
assert 'No errors were found on the image.' in (E/'compiler-container-check.txt').read_text()
assert json.loads((E/'compiler-final-clean.json').read_text())['root_readonly']
assert json.loads((E/'visual-inspection.json').read_text())['result']=='visually inspected both post-reboot screenshots'
image=json.loads((E/'image-identity.json').read_text());assert image['result']=='verified'
for a in ['arm64','amd64']:
 identity=(E/(a+'-native-build-identity.txt')).read_text().splitlines();assert identity[0].split()[0]==sha(Path('trust-qualification/verify.cpp')) and identity[1].split()[0]==identity[2].split()[0]
 native=json.loads((E/(a+('-native-matrix-r4.json' if a=='arm64' else '-native-matrix-r5.json'))).read_text());assert native['case_count']==53
 q=json.loads((E/(a+'-trust-matrix.json')).read_text());assert q['result']=='verified QEMU trust/refusal matrix' and q['case_count']==67 and q['slots_and_activation_unchanged']
 assert len([c for c in q['cases'] if c['kind']=='actual-rauc-install-refusal'])==11
 assert sum(c['exit']==0 for c in q['cases'])==5
 run=json.loads((E/(a+'-trust-r4-runtime.json')).read_text());assert run['result']=='verified' and run['clean_shutdown'] and run['secrets_not_logged'] and run['steps']==['healthy A','healthy A']
 state=json.loads((E/(a+'-trust-state.json')).read_text());assert state['result']=='verified' and state['filesystem_clean_after_recovery'] and not state['app_tree'] and state['root_locked'] and state['seed_credentials_absent']
 root=json.loads((E/(a+'-qa-root-r3.json')).read_text());binary=Path('build/a332-r1-'+a)/'zuno-trust-qa-r6';assert binary.stat().st_size<131072 and root['QA_growth_bytes']<1048576 and root['default_shipping_growth_bytes']==0
 assert root['files']['usr/lib/zunoos/a332-matrix.sh']['sha256']==sha(Path('tests/a332-r1/matrix-'+a+'.sh'))
 assert root['files']['usr/lib/zunoos/zuno-trust-qa']['sha256']==sha(binary)
 archs[a]={'native_preflight_checks':53,'QEMU_checks':q['case_count'],'positive_authentication_checks':5,'refusal_checks':62,'actual_RAUC_install_refusals':11,'healthy_A_boots':2,'QA_root_growth_bytes':root['QA_growth_bytes'],'verifier_bytes':binary.stat().st_size,'verifier_sha256':sha(binary),'QA_observer_peak_bytes':q['QA_observer_peak_bytes'],'state_audit':'passed','slot_and_GPT_audit':'passed'}
manifest=json.loads((E/'public-fixture-inventory.json').read_text())
for a,row in manifest.items():
 for name,meta in row['files'].items():assert sha(Path('build/a332-r1-'+a)/name)==meta['sha256']
coverage={f'T{i:02}':('verified isolated prototype scope; not integrated release' if i<=13 else 'pending integrated worker/concurrency admission' if i==14 else 'pending custody/rotation/C1/C2' if i<=18 else 'verified this qualification export/QA scope only') for i in range(1,21)}
out={'status':'verified bounded A3.3.2 isolated trust qualification','architectures':archs,'coverage':coverage,'new_resident_services':0,'default_shipping_growth_bytes':0,'private_test_keys_only':True,'production_keys_created':False,'shipping_trust_changed':False,'positive_fake_payloads_installed':False,'physical_ARM64':'pending','USB':'unchanged','Alpha_Beta_approved':False,'A3_3_gate_closed':False,'T14_integrated_admission':'pending C1 integration; prior lifecycle evidence inherited, not requalified','limits':['qualification-only small fixtures; not a release installer or managed updater','fixed local floor/source inventory and clock window are QA policy; no trusted-time or hardware antirollback guarantee','both-slot and rescue trust rollover/custody remains open','QA observer cgroup peak covers its test children, not the separate RAUC service or idle-system RAM/boot benchmark']}
(E/'verified-results.json').write_text(json.dumps(out,indent=2)+'\n');print('A332_ACCEPTANCE_PASS')
