from pathlib import Path
import json,hashlib
E=Path('evidence/a3.3.3-r1')
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
plan=json.loads((E/'planned-matrix.json').read_text());assert plan['expected_total']==44
custody=json.loads((E/'custody-rehearsal.json').read_text());assert all(custody[k] for k in ['encrypted_private_keys','wrong_recovery_key_refused','tampered_backup_refused','wrong_unlock_refused','restored_files_exact']) and not custody['managed_owner_bound']
assert json.loads((E/'backup-format-check.json').read_text())['archives']['tampered']['DER_parses']
assert json.loads((E/'key-isolation.json').read_text())['outside_source_HD2_and_all_three_builder_exports']
assert (E/'builder-key-isolation.txt').read_text().strip()=='A333_PRIVATE_SIGNER_NOT_EXPORTED'
assert (E/'native-inspection.log').read_text().count('A333_NATIVE_INSPECTION_PASS')==2
assert 'A333_COMPILER_AUDITS_PASS' in (E/'state-audits.log').read_text()
assert json.loads((E/'compiler-final-clean.json').read_text())['root_readonly']
assert 'No errors were found on the image.' in (E/'compiler-container-check.txt').read_text()
assert json.loads((E/'image-identity.json').read_text())['result']=='verified'
assert json.loads((E/'visual-inspection.json').read_text())['result']=='visually inspected both post-reboot screenshots'
archs={}
for a in ['arm64','amd64']:
 identity=(E/(a+'-native-build-identity.txt')).read_text().splitlines();assert identity[0].split()[0]==sha(Path('trust-qualification/rotation-verify.cpp')) and identity[1].split()[0]==identity[2].split()[0]
 n=json.loads((E/(a+'-native-matrix.json')).read_text());assert n['case_count']==41
 reg=json.loads((E/(a+'-regression-matrix.json')).read_text());assert reg['case_count']==53
 q=json.loads((E/(a+'-trust-matrix.json')).read_text());assert q['case_count']==44 and q['slots_and_activation_unchanged']
 expected={(c['view'],c['kind'],c['name']):c['expected'] for c in plan['cases']}
 real={(c['view'],c['kind'],c['name']):c['exit'] for c in q['cases'] if c['view']!='actual-install-refusal'};assert real==expected
 installs=[c for c in q['cases'] if c['view']=='actual-install-refusal'];assert len(installs)==3 and all(c['exit'] not in [0,124,127] for c in installs)
 old=next(c for c in installs if c['name']=='retired-old');assert 'certificate revoked' in (old['stdout']+old['stderr']).lower()
 run=json.loads((E/(a+'-rotation-r2-runtime.json')).read_text());assert (E/(a+'-rotation-r2.serial.log')).read_text(errors='replace').count('A333_BASELINE_OK')==2;assert run['baseline_checks']==8
 assert run['result']=='verified' and run['clean_shutdown'] and run['secrets_not_logged'] and run['steps']==['healthy A','healthy A']
 state=json.loads((E/(a+'-trust-state.json')).read_text());assert state['result']=='verified' and state['filesystem_clean_after_recovery'] and not state['app_tree'] and state['seed_credentials_absent'] and state['root_locked']
 root=json.loads((E/(a+'-qa-root.json')).read_text());binary=Path('build/a333-r2-'+a)/'zuno-trust-qa';assert binary.stat().st_size<131072 and root['QA_growth_bytes']<1048576 and root['default_shipping_growth_bytes']==0
 assert root['files']['usr/lib/zunoos/a333-matrix.sh']['sha256']==sha(Path('tests/a333-r1/matrix.sh')) and root['files']['usr/lib/zunoos/zuno-trust-qa']['sha256']==sha(binary)
 archs[a]={'native_rotation_checks':41,'native_prior_verification_regression_checks':53,'QEMU_rotation_checks':44,'QEMU_allows':sum(c['exit']==0 for c in q['cases']),'QEMU_refusals':sum(c['exit']!=0 for c in q['cases']),'actual_install_refusals':3,'healthy_A_boots':2,'QEMU_baseline_checks':8,'verifier_bytes':binary.stat().st_size,'verifier_sha256':sha(binary),'QA_root_growth_bytes':root['QA_growth_bytes'],'QA_observer_peak_bytes':q['QA_observer_peak_bytes'],'state_slot_GPT_audits':'passed'}
for a,r in json.loads((E/'public-fixture-inventory.json').read_text()).items():
 for name,meta in r['files'].items():assert sha(Path('build/a333-r2-'+a)/name)==meta['sha256']
result={'status':'verified bounded A3.3.3 isolated custody and rotation rehearsal','architectures':archs,'host_custody_rehearsal':'passed','production_keys_created':False,'managed_owner_bound':False,'managed_signing_ready':False,'A3_3_gate_closed':False,'Alpha_Beta_approved':False,'new_resident_services':0,'default_shipping_growth_bytes':0,'private_keys_exported':False,'physical_ARM64':'pending','USB':'unchanged','coverage':{'T15':'leaf overlap/revocation and restored signing verified in active/fallback policy snapshots','T16':'independent bootstrap exact-root authorization and incomplete-policy refusal; no durable bridge implementation','T17':'stale fallback and restored old trust acceptance limits demonstrated; no antirollback claim','T18':'encrypted private backup negative/restore and restored CA/leaf target signatures; rescue-role verification only, actual rescue boot pending C2','T19':'public export scans; archival readback required','T20':'both-ABI GUI/reboot/state/footprint qualification'},'remaining':['named human owner and backup owner before managed keys; separate physical offline backup/restore and unlock ceremony','C1/C2 shipping-worker T14 admission, actual both-slot/rescue trust convergence and interrupted durable transition','remaining A2/A4/A5/A6/B1 release gates'],'limits':['laboratory encrypted keys and random unlock file are colocated under one operator; not independent two-person custody','public-only policies temporarily bind-mounted inside disposable QEMU; original B/rescue roots not enrolled','positive miniature bundles verified/extracted only, never installed','old policy/snapshot can restore older trust; no verified boot, hardware antirollback, trusted-time or fleet-wide revocation guarantee','QA cgroup peak includes whole-slot hash page cache, excludes separate RAUC service; no idle-RAM or boot benchmark']}
(E/'verified-results.json').write_text(json.dumps(result,indent=2)+'\n');print('A333_ACCEPTANCE_PASS')
