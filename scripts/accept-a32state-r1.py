from pathlib import Path
import hashlib,json
E=Path('evidence/a3.2-statecut-r1')
def r(n):return json.loads((E/n).read_text())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
observed={}
for a in ['arm64','amd64']:
 for m in ['cut','retry','normal','cold']:assert r(a+'-'+m+'-runtime.json')['result']=='verified'
 assert r(a+'-cut-runtime.json')['actual_power_cut'] and not r(a+'-cut-runtime.json')['clean_shutdown']
 log=(E/(a+'-cut.serial.log')).read_text();assert 'STATE_ACTIVE_WRITE_GATE' in log and 'STATE_EXIT=' not in log and 'M12_INSTALL_COMPLETE' not in log and 'M12_INSTALL_PHASE state_finalized' not in log
 q=r(a+'-replay-audit.json');assert q['original_unchanged'] and q['analysis_clone_only_modified']
 original=q['cases']['original'];analysis=q['cases']['analysis'];assert original['two_keyslots'] and original['disk_recovery_accepted']
 assert analysis['post_fsck_exit']==0 and not analysis['post_needs_recovery'] and analysis['completion_marker_absent']
 assert not analysis['explicit_repair_commands_used']
 assert r(a+'-artifact-verification.json')['partial_unchanged']
 for c in ['installed','normal']:
  assert r(a+'-'+c+'-state.json')['matching_private_header_metadata']
  env=dict(x.split('=',1) for x in (E/(a+'-'+c+'-grubenv.txt')).read_text().splitlines());assert env['A_OK']=='1' and env['A_TRY']=='0'
 observed[a]={'original_needs_recovery':original['pre_needs_recovery'],'original_readonly_fsck_exit':original['pre_readonly_fsck_exit'],'clone_recovery_log':analysis['journal_recovery_log_observed'],'clone_post_fsck_exit':0,'staging_identity_present':analysis['identity_present'],'temporary_accounts_present':analysis['temporary_accounts_present'],'seed_files_present':analysis['seed_account_files_present']}
assert r('image-identity.json')['result']=='verified' and len(r('image-identity.json')['cases'])==8
assert r('compiler-final-clean.json')['loops_detached'] and 'No errors were found' in (E/'compiler-container-check.txt').read_text()
p=Path('docs/A3.2-statecut-results.txt');s=p.read_text().replace('STATUS: IN PROGRESS; no acceptance until verified-results.json.','STATUS: VERIFIED bounded checkpoint; evidence/a3.2-statecut-r1/verified-results.json.\nEight QEMU workflows, two original/analysis journal audits, four successful-state\naudits, eight Root A/GPT checks and eight file readbacks passed.')
s+='\nObserved journal/staging results (not assumed persistence guarantees):\n'
for a,v in observed.items():s+=a+': '+json.dumps(v,sort_keys=True)+'\n'
p.write_text(s)
p=Path('docs/A3.2-statecut-plan.txt');p.write_text(p.read_text().replace('(in progress)','(bounded checkpoint verified)'))
text='''

A3.2-statecut mounted encrypted-state guest stop — 21 November 2026
Verified eight QEMU workflows across x86-64/ARM64: controlled guest stop after
real password tool returns with encrypted state mounted, same-name refusal/fresh
retry and ordinary/cold keyboard desktops. Original partial hashes unchanged;
final/header/completion absent at cut. Only fresh analysis copies undergo normal
ext4 mount/journal replay, with clean post-unmount fsck/no recovery flag and no
generic repair command. Observed flags/transitional files recorded in report.
Four successful-state/key/header/fsck audits, eight Root A/GPT checks and eight
file readbacks pass. Exact qualified product tools/root/packages unchanged;
native/package qualifications inherited. Cut/analysis fixtures are not boot or
resume candidates. No physical cache power-loss or all-timing guarantee.
HD2 build/a32state-r1-*; evidence/a3.2-statecut-r1/verified-results.json; local
report/source/evidence releases/A3.2-statecut. Preserve original partials, clones
and all older identities; private QA values/headers/keys excluded. Other key/
header/backup/cleanup/post-link errors, update/rollback, trust, A2 input/sleep,
physical ARM64/current ThinkPad and Alpha/Beta remain open. USB unchanged.
'''
for name in ['AGENTS.md','README.md','docs/milestones.md','docs/Release-Readiness-Checklist.txt','docs/A3-plan.txt','docs/A3.2-remaining-matrix.txt']:
 p=Path(name);assert 'A3.2-statecut mounted encrypted-state guest stop —' not in p.read_text();p.write_text(p.read_text()+text)
docs=['AGENTS.md','README.md','docs/milestones.md','docs/Release-Readiness-Checklist.txt','docs/A3-plan.txt','docs/A3.2-remaining-matrix.txt']+['docs/A3.2-statecut-'+n+'.txt' for n in ['results','plan','operator-guide','reproduction']]
sources=list(Path('scripts').glob('*a32state*'))+list(Path('tests/a32state').glob('*'));(E/'source-identity.json').write_text(json.dumps({str(p):sha(p) for p in sources if p.is_file()},indent=2)+'\n')
p=E/'verified-results.json';assert not p.exists();p.write_text(json.dumps({'status':'verified bounded A3.2-statecut mounted encrypted-state guest stop','date':'2026-11-21','architectures':['arm64','amd64'],'observed_journal_results':observed,'physical_power_loss_tested':False,'Alpha_Beta_approved':False,'full_A3_gate_closed':False,'physical_ARM64':'pending','current_ThinkPad':'pending','USB':'unchanged','product_growth_bytes':0,'document_sha256':{s:sha(Path(s)) for s in docs},'evidence_sha256':{str(s):sha(s) for s in E.glob('*.json') if s.name not in ['verified-results.json','publication-verification.json']}},indent=2)+'\n');print('STATE_BOUNDED_CHECKPOINT_VERIFIED')
