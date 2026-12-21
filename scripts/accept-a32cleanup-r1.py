from pathlib import Path
import hashlib,json,subprocess
E=Path('evidence/a3.2-cleanup-r1')
def r(n):return json.loads((E/n).read_text())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
artifacts={};observed={}
for a in ['arm64','amd64']:
 for m in ['unlinkfail','syncfail','retry','normal','cold']:assert r(a+'-'+m+'-runtime.json')['result']=='verified'
 for c,marker,error in [('unlinkfail','CLEANUP_INJECTED_UNLINK_EACCES','published image exists; partial cleanup failed'),('syncfail','CLEANUP_INJECTED_FINAL_FSYNC_EIO','publication cleanup directory sync failed; inspect final path')]:
  fault=r(a+'-'+c+'-runtime.json');assert not fault['actual_power_cut'] and fault['clean_shutdown'] and not fault['ambiguous_originals_booted']
  log=(E/(a+'-'+c+'.serial.log')).read_text();assert marker in log and 'M12_INSTALL_COMPLETE' not in log and error in log and 'M12_INSTALL_PHASE state_finalized' in log
 retry=(E/(a+'-retry.serial.log')).read_text();assert 'CLEANUP_REUSE_REFUSED' in retry and 'M12_INSTALL_COMPLETE' in retry and 'CLEANUP_INJECTED_' not in retry
 q=r(a+'-artifact-verification.json');assert q['result']=='verified' and q['ambiguous_finals_unchanged'] and q['private_backups_unchanged'] and q['unlink_case_final_partial_same_inode'] and q['unlink_case_link_count']==2 and q['sync_case_partial_absent'] and q['sync_case_link_count']==1 and not q['ambiguous_originals_booted'];artifacts[a]=q
 for c in ['unlinkfail','syncfail','installed','normal']:
  state=r(a+'-'+c+'-state.json');assert state['result']=='verified' and state['matching_private_header_metadata'] and state['internal_completion_marker_matches_identity'] and state['read_only'] and state['LUKS_keyslots']==2 and state['root_locked'] and all(state['credentials'].values())
  env=dict(x.split('=',1) for x in (E/(a+'-'+c+'-grubenv.txt')).read_text().splitlines());assert env['A_OK']=='1' and env['A_TRY']=='0'
 assert len({r(a+'-'+c+'-state.json')['machine_id'] for c in ['unlinkfail','syncfail','installed']})==3
 assert len({r(a+'-'+c+'-state.json')['LUKS_uuid'] for c in ['unlinkfail','syncfail','installed']})==3
 observed[a]={'missing_success_receipt_in_both_faults':True,'internal_completion_markers_present':True,'unlink_case_same_inode_final_partial_links':2,'sync_case_final_links':1,'sync_case_partial_absent':True,'ambiguous_originals_not_booted':True,'fresh_retry_normal_cold_desktop_pass':True}
assert r('image-identity.json')['result']=='verified' and len(r('image-identity.json')['cases'])==8
assert r('compiler-final-clean.json')['loops_detached'] and r('compiler-final-clean.json')['root_readonly'] and 'No errors were found' in (E/'compiler-container-check.txt').read_text()
assert r('visual-inspection.json')['result']=='verified'
for a in ['arm64','amd64']:
 assert 'CLEANUP_NATIVE_HOOK_PROBE_PASS '+a in (E/'probe-final.log').read_text()
 assert r('stage-preparation.json')[a+'-retry']['QA_hooks']==False
 for c in ['unlinkfail','syncfail']:assert r('stage-preparation.json')[a+'-'+c]['QA_hooks']
assert r('footprint.json')['product_growth_bytes']==r('footprint.json')['root_growth_bytes']==r('footprint.json')['new_resident_services']==0
assert all(v['result']=='verified exact inherited package and product source' for v in r('package-identity.json').values())
(E/'artifact-verification.json').write_text(json.dumps({'result':'verified','architectures':artifacts,'distinct_principal_image_reads':8,'partial_aliases_not_double_counted':True},indent=2)+'\n')
p=Path('docs/A3.2-cleanup-results.txt');s=p.read_text();assert 'STATUS: IN PROGRESS' in s;s=s.replace('STATUS: IN PROGRESS; no acceptance until verified-results.json.','STATUS: VERIFIED bounded checkpoint; evidence/a3.2-cleanup-r1/verified-results.json.\nTen QEMU workflows, eight read-only state/key/header/fsck audits, eight Root A/GPT\nchecks and eight distinct principal-image full reads passed.');s+='\nVerified architecture results:\n'
for a,v in observed.items():s+=a+': '+json.dumps(v,sort_keys=True)+'\n'
s+='\nSource provenance: uncommitted checkpoint snapshot; repository HEAD '+subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip()+'.\nSee source-identity.json and source archive for the actual checkpoint bytes.\n'
p.write_text(s)
p=Path('docs/A3.2-cleanup-plan.txt');p.write_text(p.read_text().replace('(in progress)','(bounded checkpoint verified)'))
text='''

A3.2-cleanup publication cleanup error checkpoint — 22 November 2026
Verified ten QEMU workflows across x86-64/ARM64: injected partial-unlink EACCES
and final cleanup-directory-fsync EIO, same-name refusal for both/fresh retry,
ordinary/cold keyboard desktops. Unlink failure retains final+partial as two names
for one inode; final sync failure retains final alone after real partial unlink.
Both retain matching private backups/internal completion markers but no command
success receipt. Ambiguous originals unbooted; full image/backup hashes unchanged.
Eight read-only state/key/header/fsck audits, eight Root A/GPT checks and eight
image readbacks pass. Product binaries/packages/root unchanged; zero growth/new
resident services; native/package qualification inherited. Faults are synthetic
returns followed by clean sync/shutdown, not real hardware crash durability.
HD2 build/a32cleanup-r1-*; canonical evidence/a3.2-cleanup-r1/verified-results.json;
local publication releases/A3.2-cleanup. Preserve all originals, partial aliases,
private backups and older fixtures; private QA values/headers/keys excluded from
archives. Google Drive remains temporarily closed. Attached apps/settings spec is
reference only; user says ignore its completed milestone claims; verified repo
evidence controls status. Other write/header/storage failures, candidate-specific
A/B update interruption/rollback, startup recovery/trust, A2 input/sleep, current
ThinkPad/physical ARM64 and Alpha/Beta remain open. Full A3 not closed; USB unchanged.
'''
for name in ['AGENTS.md','README.md','docs/milestones.md','docs/Release-Readiness-Checklist.txt','docs/A3-plan.txt','docs/A3.2-remaining-matrix.txt']:
 p=Path(name);assert 'A3.2-cleanup publication cleanup error checkpoint —' not in p.read_text();p.write_text(p.read_text()+text)
docs=['AGENTS.md','README.md','docs/milestones.md','docs/Release-Readiness-Checklist.txt','docs/A3-plan.txt','docs/A3.2-remaining-matrix.txt']+['docs/A3.2-cleanup-'+n+'.txt' for n in ['results','plan','operator-guide','reproduction']]
sources=list(Path('scripts').glob('*a32cleanup*'))+list(Path('tests/a32cleanup-r1').glob('*'));(E/'source-identity.json').write_text(json.dumps({'repository_HEAD':subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip(),'snapshot_is_uncommitted':True,'source_sha256':{str(p):sha(p) for p in sources if p.is_file()}},indent=2)+'\n')
p=E/'verified-results.json';assert not p.exists();p.write_text(json.dumps({'status':'verified bounded A3.2-cleanup publication cleanup errors','date':'2026-11-22','architectures':['arm64','amd64'],'observed':observed,'QEMU_workflows':10,'read_only_state_audits':8,'Root_A_GPT_checks':8,'distinct_principal_readbacks':8,'physical_power_loss_tested':False,'real_hardware_errors_tested':False,'Alpha_Beta_approved':False,'full_A3_gate_closed':False,'physical_ARM64':'pending','current_ThinkPad':'pending','USB':'unchanged','product_growth_bytes':0,'document_sha256':{s:sha(Path(s)) for s in docs},'evidence_sha256':{str(s):sha(s) for s in E.glob('*.json') if s.name not in ['verified-results.json','publication-verification.json']}},indent=2)+'\n');print('CLEANUP_BOUNDED_CHECKPOINT_VERIFIED')
