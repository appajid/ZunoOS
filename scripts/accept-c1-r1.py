from pathlib import Path
import json,hashlib
E=Path('evidence/c1-r1')
def read(n):return json.loads((E/n).read_text())
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
assert read('test-key-isolation.json')['new_private_keys_outside_source_HD2_and_builder_exports']
assert not read('test-key-isolation.json')['production_keys_created']
assert read('component-audit.json')['result']=='verified'
assert read('inherited-desktop-source.json')['all_match'] and read('inherited-desktop-source.json')['manifest_matches_accepted_publication_pin']
assert read('image-identity.json')['result']=='verified'
assert read('compiler-final-clean.json')['root_readonly']
assert 'No errors were found on the image.' in (E/'compiler-container-check.txt').read_text()
assert read('visual-inspection.json')['both_architectures_inspected']
assert read('pointer-conclusion.json')['power_dock_click_selection_confirmation_after_logout_login']=='passed'
rows={}
for a in ['arm64','amd64']:
 assert '13 passed; 0 failed' in (E/(a+'-updater-build.log')).read_text()
 assert '10 passed; 0 failed' in (E/(a+'-install-tools-build.log')).read_text()
 assert len(read(a+'-QA-clone.json')['GPT_derived_root_offsets'])==2
 d=Path('build/c1-r2-'+a);roots=read(a+'-roots.json');package=read(a+'-package.json');components=read('component-audit.json')['architectures'][a]
 assert roots['shipping_QA_agent_absent'] and roots['seed_accounts_locked'] and roots['ordinary_growth_bytes']<1048576
 assert len(package['negative_controls'])==5 and all(c['refused'] for c in package['negative_controls'])
 identity=read('candidate-identity.json')['architectures'][a]
 assert identity['files']['install-template.img']['sha256']==package['template_sha256']
 for name,record in roots['roots'].items():assert components['roots'][name]['sha256']==record['sha256']
 for source,h in package['sources'].items():assert sha(Path(source))==h==components['sources'][source]
 for case in ['install','normal','cold','updates']:
  r=read(a+'-'+case+'-runtime.json');assert r['result'].startswith('verified')
  if case!='install':assert r['clean_shutdown'] and r['secrets_not_logged']
 run=read(a+'-updates-runtime.json');assert run['actual_worker_install_refusals']==9 and run['actual_worker_trusted_installs']==3 and run['failed_health_fallback'] and run['fresh_retry']
 assert run['steps']==['healthy A','healthy B','healthy B','healthy A','healthy A']
 admission=read(a+'-admission.json');assert len(admission['negative_cases'])==9 and all(c['exit']==1 for c in admission['negative_cases'])
 assert all(admission[k] for k in ['concurrent_request_refused_without_receipt_change','pending_never_reported_ready','worker_main_SIGKILL_and_control_group_cleanup','slot_and_activation_unchanged','config_shadow_refused'])
 for case in ['normal','trust']:
  state=read(a+'-'+case+'-state.json');assert state['result']=='verified' and state['filesystem_clean_after_recovery'] and not state['app_tree'] and state['seed_credentials_absent'] and state['root_locked'] and state['matching_private_header_metadata']
 pre=read(a+'-large-preflight.json');assert pre['valid_exit']==0 and pre['tampered_exit']!=0 and pre['fixture_is_verify_only_never_install']
 signed=read(a+'-signed-artifacts.json');assert not signed['private_signing_keys_exported']
 rows[a]={'candidate':'zunoos-c1-r2-'+a,'ordinary_root_growth_bytes':roots['ordinary_growth_bytes'],'verifier_bytes':(d/'zuno-trust').stat().st_size,'updater_bytes':(d/'zuno-update').stat().st_size,'fresh_provision_and_ordinary_login_persistence':'passed','native_updater_tests':13,'native_installer_tests':10,'package_refusals':5,'actual_worker_refusals':9,'trusted_worker_installs':3,'healthy_QA_boots':5,'deliberate_failed_health_boots':1,'concurrent_worker_refusal_and_worker_loss':'passed','fallback_retry_and_reboot':'passed','read_only_state_component_slot_GPT_audits':'passed','ordinary_QA_agent_absent':True,'native_large_bundle_payload_tamper_refused':True,'template_sha256':package['template_sha256'],'ordinary_roots':{n:v for n,v in roots['roots'].items() if n.startswith('ordinary')}}
result={'status':'verified C1 integrated candidate with isolated test trust','architectures':rows,'new_resident_services':0,'existing_veritysetup_dependency_reused':True,'worker_MemoryMax_bytes':67108864,'worker_TasksMax':16,'idle_RAM_or_boot_benchmark_performed':False,'private_authority_keys_exported':False,'production_keys_created':False,'managed_owner_bound':False,'C1_engineering_exit':'passed','focused_pointer_automation_correction':'passed; USB tablet selected, no product change','A3_2_gate_closed':False,'A3_3_gate_closed':False,'Alpha_Beta_approved':False,'physical_ARM64':'pending','USB':'unchanged','remaining':['C2 independent install/rescue media and matching-header/wrong-backup operator tests','C3 boot-state failure and known-good recovery contract','managed key owners, physically separate offline custody/restore, authenticated rotation across actual fallback/rescue and interrupted transitions','remaining A2/A4/A5/A6/B1 release gates; current ThinkPad and advertised Wine scope retests'],'limits':['isolated laboratory update CA only; installer package is exact-byte engineering inventory, not managed signed release metadata','ordinary roots contain no QA agent or preset account password; update/rollback runtime exercised with explicit QA-only observer roots whose core updater/verifier/policy are identical','synthetic prior-ready receipt exists only in QA interruption fault fixture; it is not a completed prior update','worker SIGKILL is process interruption, not physical power-loss proof','static version floor 1.0.0 permits intentional older-version rollback within policy; no hardware antirollback, secure boot or trusted-time guarantee','no independent rescue boot or physical ARM64 qualification; no idle memory/boot-time benchmark']}
(E/'verified-results.json').write_text(json.dumps(result,indent=2)+'\n');print('C1_ACCEPTANCE_PASS')
