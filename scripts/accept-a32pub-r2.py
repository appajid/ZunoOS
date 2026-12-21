from pathlib import Path
import hashlib,json
E=Path('evidence/a3.2-publish-r2')
def r(n):return json.loads((E/n).read_text())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
artifacts={};observed={}
for a in ['arm64','amd64']:
 for m in ['fault','retry','normal','cold']:assert r(a+'-'+m+'-runtime.json')['result']=='verified'
 fault=r(a+'-fault-runtime.json');assert not fault['actual_power_cut'] and fault['clean_shutdown'] and fault['final_partial_same_inode'] and fault['link_count']==2
 log=(E/(a+'-fault.serial.log')).read_text();assert 'PUB_INJECTED_POSTLINK_FSYNC_EIO' in log and 'M12_INSTALL_COMPLETE' not in log and 'published image directory sync failed; inspect final path' in log and 'M12_INSTALL_PHASE state_finalized' in log
 retry=(E/(a+'-retry.serial.log')).read_text();assert 'PUB_REUSE_REFUSED' in retry and 'M12_INSTALL_COMPLETE' in retry and 'PUB_INJECTED_' not in retry
 q=r(a+'-artifact-verification.json');assert q['result']=='verified' and q['ambiguous_final_unchanged'] and q['private_backup_unchanged'] and q['final_partial_same_inode'] and q['final_link_count']==2 and not q['ambiguous_original_booted'];artifacts[a]=q
 for c in ['published','installed','normal']:
  state=r(a+'-'+c+'-state.json');assert state['result']=='verified' and state['matching_private_header_metadata'] and state['internal_completion_marker_matches_identity'] and state['read_only'] and state['LUKS_keyslots']==2 and state['root_locked']
  assert all(state['credentials'].values())
  env=dict(x.split('=',1) for x in (E/(a+'-'+c+'-grubenv.txt')).read_text().splitlines());assert env['A_OK']=='1' and env['A_TRY']=='0'
 assert r(a+'-published-state.json')['machine_id']!=r(a+'-installed-state.json')['machine_id']
 assert r(a+'-published-state.json')['LUKS_uuid']!=r(a+'-installed-state.json')['LUKS_uuid']
 observed[a]={'missing_command_success_receipt':True,'internal_completion_marker_present':True,'same_inode_final_partial_links':2,'ambiguous_original_not_booted':True,'fresh_retry_normal_cold_desktop_pass':True}
assert r('image-identity.json')['result']=='verified' and len(r('image-identity.json')['cases'])==6
assert r('compiler-final-clean.json')['loops_detached'] and r('compiler-final-clean.json')['root_readonly'] and 'No errors were found' in (E/'compiler-container-check.txt').read_text()
assert r('visual-inspection.json')['result']=='verified'
assert 'PUB_NATIVE_HOOK_PROBE_PASS arm64' in (E/'probe-final.log').read_text() and 'PUB_NATIVE_HOOK_PROBE_PASS amd64' in (E/'probe-final.log').read_text()
assert r('footprint.json')['product_growth_bytes']==r('footprint.json')['root_growth_bytes']==r('footprint.json')['new_resident_services']==0
assert all(v['result']=='verified exact inherited package and product source' for v in r('package-identity.json').values())
(E/'artifact-verification.json').write_text(json.dumps({'result':'verified','architectures':artifacts,'distinct_principal_image_reads':6,'partial_aliases_not_double_counted':True},indent=2)+'\n')
p=Path('docs/A3.2-publish-results.txt');s=p.read_text();assert 'STATUS: IN PROGRESS' in s;s=s.replace('STATUS: IN PROGRESS; no acceptance until verified-results.json.','STATUS: VERIFIED bounded checkpoint; evidence/a3.2-publish-r2/verified-results.json.\nEight QEMU workflows, six read-only state/key/header/fsck audits, six Root A/GPT\nchecks and six distinct principal-image full reads passed.');p.write_text(s)
p=Path('docs/A3.2-publish-plan.txt');p.write_text(p.read_text().replace('(in progress)','(bounded checkpoint verified)').replace('Canonical pending evidence:','Canonical acceptance evidence:'))
text='''

A3.2-publish post-link directory-sync error checkpoint — 22 November 2026
Verified eight QEMU workflows across x86-64/ARM64: injected post-link directory
fsync EIO, same-name refusal/fresh retry and ordinary/cold keyboard desktops.
Error retains final+partial as two names for one inode and matching private
backup, with internal completion marker but no command success receipt. Original
ambiguous image remains unbooted; full hashes unchanged. Six read-only state/key/
header/fsck audits, six Root A/GPT checks and six distinct image readbacks pass.
Qualified product binaries/packages/root unchanged; zero growth/new resident
services; native/package qualification inherited. Fault is synthetic EIO followed
by clean sync/shutdown, not real storage/power-loss durability. R1 prepublication
pilots safely refused extra Google Drive upload links; retained unchanged. R2
uses fresh HD2 build/a32pub-r2-* with Drive temporarily quit; canonical evidence
is evidence/a3.2-publish-r2/verified-results.json; local publication releases/A3.2-publish.
Preserve ambiguous hardlinks, backups and all prior fixtures. Private QA values,
headers and signing keys excluded from publication. Craft clean-room inspection
limit recorded; no Craft binary finding claimed. Other publication/cleanup/write
failures, update/rollback, trust/custody, A2 input/sleep, current ThinkPad/physical
ARM64 and Alpha/Beta remain open; full A3 not closed; USB unchanged.
'''
for name in ['AGENTS.md','README.md','docs/milestones.md','docs/Release-Readiness-Checklist.txt','docs/A3-plan.txt','docs/A3.2-remaining-matrix.txt']:
 p=Path(name);assert 'A3.2-publish post-link directory-sync error checkpoint —' not in p.read_text();p.write_text(p.read_text()+text)
docs=['AGENTS.md','README.md','docs/milestones.md','docs/Release-Readiness-Checklist.txt','docs/A3-plan.txt','docs/A3.2-remaining-matrix.txt']+['docs/A3.2-publish-'+n+'.txt' for n in ['results','plan','operator-guide','reproduction']]
sources=list(Path('scripts').glob('*a32pub*r2*'))+list(Path('tests/a32pub-r2').glob('*'));(E/'source-identity.json').write_text(json.dumps({str(p):sha(p) for p in sources if p.is_file()},indent=2)+'\n')
p=E/'verified-results.json';assert not p.exists();p.write_text(json.dumps({'status':'verified bounded A3.2-publish post-link directory-sync error','date':'2026-11-22','architectures':['arm64','amd64'],'observed':observed,'QEMU_workflows':8,'read_only_state_audits':6,'Root_A_GPT_checks':6,'distinct_principal_readbacks':6,'physical_power_loss_tested':False,'real_hardware_EIO_tested':False,'Alpha_Beta_approved':False,'full_A3_gate_closed':False,'physical_ARM64':'pending','current_ThinkPad':'pending','USB':'unchanged','product_growth_bytes':0,'document_sha256':{s:sha(Path(s)) for s in docs},'evidence_sha256':{str(s):sha(s) for s in E.glob('*.json') if s.name not in ['verified-results.json','publication-verification.json']}},indent=2)+'\n');print('PUB_BOUNDED_CHECKPOINT_VERIFIED')
