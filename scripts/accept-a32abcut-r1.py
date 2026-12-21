from pathlib import Path
import json,hashlib,subprocess
E=Path('evidence/a3.2-abcut-r1')
def r(n):return json.loads((E/n).read_text())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
observed={};artifacts={};footprint={}
assert (E/'native-probes.exit').read_text().strip()=='0'
for a in ['arm64','amd64']:
 assert 'ABCUT_NATIVE_GATE_PASS '+a in (E/'probe.log').read_text();assert r(a+'-runtime-verification.json')['result']=='verified' and r(a+'-runtime-verification.json')['actual_VM_stops']==1 and r(a+'-runtime-verification.json')['healthy_starts']==6
 cut=r(a+'-cut-runtime.json');resume=r(a+'-resume-runtime.json');assert cut['actual_VM_stop'] and not cut['clean_shutdown'] and cut['test_fdatasync_before_stop'] and cut['real_B_write_bytes_before_stop']==16777216 and resume['clean_shutdown'] and not resume['actual_VM_stop']
 c=r(a+'-cut-state.json');assert c['result']=='verified read-only original-cut state' and c['original_mounted_readonly_noload'] and c['original_never_repaired_or_booted'] and c['B_not_activated'] and c['keyslots']==2 and c['matching_private_header_metadata'] and c['disk_recovery_accepted'] and c['readonly_fsck_exit'] in [0,4]
 j=r(a+'-journal-audit.json');assert j['result']=='verified separate analysis clone journal replay' and j['post_fsck_exit']==0 and not j['post_needs_recovery'] and j['only_analysis_clone_mounted_rw'] and not j['generic_repair_used'] and j['identity_shadow_note_unchanged']
 st=r(a+'-resume-state.json');base=json.loads(Path('evidence/a3.2-cleanup-r1',a+'-normal-state.json').read_text());assert st['result']=='verified' and st['filesystem_clean_after_recovery'] and st['matching_private_header_metadata'] and st['read_only'] and st['LUKS_keyslots']==2 and all(st['credentials'].values());assert st['machine_id']==base['machine_id'] and st['shadow_sha256']==base['shadow_sha256'] and st['user_tree']==base['user_tree'] and st['app_tree']==base['app_tree'] and st['staging_file_removed_after_retry']
 receipt=r(a+'-receipt-transition.json');assert receipt['result']=='verified' and receipt['fresh_request_id'] and receipt['old_request'][2]=='pending' and receipt['new_request'][2]=='ready' and receipt['old_request'][0]!=receipt['new_request'][0]
 env=dict(x.split('=',1) for x in (E/(a+'-resume-grubenv.txt')).read_text().splitlines());assert env['A_OK']=='1' and env['A_TRY']=='0' and env['B_OK']=='1' and env['B_TRY']=='0' and env['ORDER'].split()==['A','B']
 artifact=r(a+'-artifact-verification.json');assert artifact['result']=='verified' and artifact['original_cut_unchanged'] and artifact['original_never_booted'] and artifact['replay_only_on_separate_clones'];artifacts[a]=artifact
 for n in ['clone-identity','journal-clone-identity']:assert r(a+'-'+n+'.json')['clone_sha256']==cut['cut_image_sha256']
 p=r(a+'-payloads.json');assert p['result']=='verified QA-only source delta' and p['default_growth_bytes']==p['new_default_services']==0 and p['existing_native_binaries_unchanged'];footprint[a]={'default_root_growth_bytes':0,'new_default_services':0,'QA_delta_from_previous_QA_root':p['QA_growth_bytes'],'inherited_QA_observer_services':1,'QA_only_new_shared_library':1}
 observed[a]={'cut_grubenv':c['grubenv'],'original_needs_recovery':c['needs_recovery'],'original_readonly_fsck_exit':c['readonly_fsck_exit'],'receipt_visible_without_replay':c['receipt_visible_without_replay'],'analysis_recovery_log_observed':j['recovery_log_observed'],'analysis_post_fsck_exit':0,'pending_to_fresh_ready_request':True,'final_grubenv':env,'identity_shadow_user_tree_preserved':True}
assert r('image-identity.json')['result']=='verified' and len(r('image-identity.json')['cases'])==6 and r('image-identity.json')['slot_A_unchanged'] and r('image-identity.json')['partial_B_proven_on_original'] and r('image-identity.json')['journal_view_slots_unchanged'] and r('image-identity.json')['GPT_identity_preserved']
assert r('compiler-final-clean.json')['loops_detached'] and r('compiler-final-clean.json')['SDK_mounts_absent'] and r('compiler-final-clean.json')['root_readonly'] and 'No errors were found' in (E/'compiler-container-check.txt').read_text();assert r('visual-inspection.json')['result']=='verified'
(E/'artifact-verification.json').write_text(json.dumps({'result':'verified','architectures':artifacts,'raw_image_readbacks':6,'original_cut_images_unchanged':True},indent=2)+'\n');(E/'footprint.json').write_text(json.dumps(footprint,indent=2)+'\n')
p=Path('docs/A3.2-abcut-results.txt');s=p.read_text();assert 'STATUS: IN PROGRESS' in s;s=s.replace('STATUS: IN PROGRESS; no acceptance until verified-results.json.','STATUS: VERIFIED bounded checkpoint; evidence/a3.2-abcut-r1/verified-results.json.\nFour QEMU workflows / twelve healthy starts, two actual VM stops, two original\nread-only inspections, two analysis journal-replay audits, two clean recovered-state\naudits, six slot/GPT checks and six whole-image readbacks passed.');s+='\nObserved per-architecture journal, receipt and boot-state results:\n'
for a in ['arm64','amd64']:s+=a+': '+json.dumps(observed[a],sort_keys=True)+'\n'
s+='\nSource provenance: uncommitted checkpoint snapshot; repository HEAD '+subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip()+'. Source hashes/archive identify actual checkpoint bytes.\n';p.write_text(s)
p=Path('docs/A3.2-abcut-plan.txt');p.write_text(p.read_text().replace('(in progress)','(bounded checkpoint verified)'))
text='''

A3.2-abcut mid-inactive-slot-write interruption — 22 November 2026
Verified four QEMU workflows across x86-64/ARM64: twelve healthy starts and two
actual VM stops after exactly16MiB real inactive B writes plus QA fdatasync,
before ready/activation. Original cut images frozen/unbooted/full hashes unchanged;
only verified separate copies recover. Original readonly-noload views can omit
committed receipt metadata; initial auditor assumption corrected with failed source/
log retained. Separate analysis-clone normal journal replay reveals pending,
clears recovery flag and fsck0; recovered A refuses interrupted status as ready.
Fresh full signed retry uses a new request ID, B/cold B, operator rollback A/cold A
pass with current identity/shadow/user-tree contents, mode and ownership preserved.
Two original inspections, two analysis replay and two clean recovered state audits,
six slot/GPT checks and six full-image reads pass. A unchanged; cut/analysis B have
only partial payload, retried B exact prior signed v2. Product native/kernel/default
root/services unchanged; test-only library/dropin/observer delta separately recorded.
HD2 build/a32abcut-r1-*; evidence/a3.2-abcut-r1/verified-results.json; local publication
releases/A3.2-abcut. Preserve original cut/resume/journal-view identities, QA roots,
signed bundle and private backup sources; private values/headers/keys excluded.
No physical power/cache-loss, other cut timing, GUI rollback or production trust
claim. Next other interruption boundaries; full A3/A2 input-sleep-authorization,
current ThinkPad/physical ARM64 and Alpha/Beta remain open; USB unchanged; Google
Drive closed. Attached document milestone claims still ignored per user.
'''
for name in ['AGENTS.md','README.md','docs/milestones.md','docs/Release-Readiness-Checklist.txt','docs/A3-plan.txt','docs/A3.2-remaining-matrix.txt']:
 p=Path(name);assert 'A3.2-abcut mid-inactive-slot-write interruption —' not in p.read_text();p.write_text(p.read_text()+text)
docs=['AGENTS.md','README.md','docs/milestones.md','docs/Release-Readiness-Checklist.txt','docs/A3-plan.txt','docs/A3.2-remaining-matrix.txt']+['docs/A3.2-abcut-'+n+'.txt' for n in ['results','plan','operator-guide','reproduction']]
sources=list(Path('scripts').glob('*a32abcut*'))+list(Path('tests/a32abcut-r1').glob('*'));(E/'source-identity.json').write_text(json.dumps({'repository_HEAD':subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip(),'snapshot_is_uncommitted':True,'source_sha256':{str(p):sha(p) for p in sources if p.is_file()}},indent=2)+'\n')
p=E/'verified-results.json';assert not p.exists();p.write_text(json.dumps({'status':'verified bounded A3.2-abcut interrupted inactive-slot write recovery retry rollback','date':'2026-11-22','architectures':['arm64','amd64'],'observed':observed,'QEMU_workflows':4,'healthy_starts':12,'actual_VM_stops':2,'real_B_write_bytes_before_stop':16777216,'test_fdatasync_before_stop':True,'original_readonly_inspections':2,'analysis_journal_replay_audits':2,'clean_recovered_state_audits':2,'slot_GPT_checks':6,'whole_image_readbacks':6,'original_cut_images_preserved':True,'physical_power_loss_tested':False,'all_interruption_boundaries_closed':False,'production_trust':False,'Alpha_Beta_approved':False,'full_A3_gate_closed':False,'physical_ARM64':'pending','current_ThinkPad':'pending','USB':'unchanged','default_root_growth_bytes':0,'document_sha256':{n:sha(Path(n)) for n in docs},'evidence_sha256':{str(s):sha(s) for s in E.glob('*.json') if s.name not in ['verified-results.json','publication-verification.json']}},indent=2)+'\n');print('ABCUT_BOUNDED_CHECKPOINT_VERIFIED')
