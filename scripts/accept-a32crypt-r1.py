from pathlib import Path
import json,hashlib
E=Path('evidence/a3.2-crypt-r1')
def r(n):return json.loads((E/n).read_text())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
for a in ['arm64','amd64']:
 for m in ['keyfail','headerfail','retry','normal','cold']:assert r(a+'-'+m+'-runtime.json')['result']=='verified'
 for f in ['keyfail','headerfail']:
  state=r(a+'-'+f+'-state.json');assert state['result']=='verified' and state['final_header_absent']
  assert r(a+'-'+f+'-runtime.json')['clean_shutdown'] and not r(a+'-'+f+'-runtime.json')['actual_power_cut']
 assert r(a+'-headerfail-state.json')['new_login_hash_verified']
 assert r(a+'-artifact-verification.json')['failed_partials_unchanged']
 for c in ['installed','normal']:
  assert r(a+'-'+c+'-state.json')['matching_private_header_metadata']
  env=dict(x.split('=',1) for x in (E/(a+'-'+c+'-grubenv.txt')).read_text().splitlines());assert env['A_OK']=='1' and env['A_TRY']=='0'
assert r('image-identity.json')['result']=='verified' and r('compiler-final-clean.json')['loops_detached']
assert len(r('image-identity.json')['cases'])==8
assert 'No errors were found' in (E/'compiler-container-check.txt').read_text()
text='''

A3.2-crypt key/header command-failure checkpoint — 21 November 2026
Verified ten QEMU workflows across x86-64/ARM64: injected recovery-key-add and
header-backup command failures, fresh retry and ordinary/cold keyboard desktops.
Failure cleanup/refusal, private partial preservation, no final/header and exact
retained hashes pass. Independent failure-state audits show disk-only/unformatted
state for failed key addition and two-key/clean prepared state/no completion for
failed header backup. Successful key/header/state/fsck/identity/data audits, eight
Root A/GPT checks and eight principal-file readbacks pass. Product binaries/root/
services unchanged; native/package qualifications inherited, no new runs claimed.
New HD2 profiles build/a32crypt-r1-*; evidence/a3.2-crypt-r1/verified-results.json;
local report/source/evidence releases/A3.2-crypt. Preserve all prior identities and
new partials. QA wrappers absent from retry/normal root/packages. Private QA
credentials, headers and signing keys excluded. These are pre-command nonzero
exits, not actual storage faults or cuts. Encrypted-state power cuts, mid-write/
cleanup/post-link failures, update/rollback, trust, A2 input/sleep, physical ARM64/
current ThinkPad and Alpha/Beta admission remain open. USB unchanged.
'''
for name in ['AGENTS.md','README.md','docs/milestones.md','docs/Release-Readiness-Checklist.txt','docs/A3-plan.txt','docs/A3.2-remaining-matrix.txt']:
 p=Path(name);assert 'A3.2-crypt key/header command-failure checkpoint —' not in p.read_text();p.write_text(p.read_text()+text)
p=Path('docs/A3.2-crypt-results.txt');p.write_text(p.read_text().replace('STATUS: IN PROGRESS; no acceptance until verified-results.json.','STATUS: VERIFIED bounded checkpoint; evidence/a3.2-crypt-r1/verified-results.json.\nTen QEMU workflows, eight state audits, eight Root A/GPT checks and eight\nprincipal-file full readbacks passed. Full A3 and Alpha/Beta remain open.'))
p=Path('docs/A3.2-crypt-plan.txt');p.write_text(p.read_text().replace('In progress.','Bounded checkpoint verified.'))
docs=['AGENTS.md','README.md','docs/milestones.md','docs/Release-Readiness-Checklist.txt','docs/A3-plan.txt','docs/A3.2-remaining-matrix.txt']+['docs/A3.2-crypt-'+n+'.txt' for n in ['results','plan','operator-guide','reproduction']]
sources=list(Path('scripts').glob('*a32crypt*'))+list(Path('tests/a32crypt').glob('*'));(E/'source-identity.json').write_text(json.dumps({str(p):sha(p) for p in sources if p.is_file()},indent=2)+'\n')
p=E/'verified-results.json';assert not p.exists();p.write_text(json.dumps({'status':'verified bounded A3.2-crypt key and header command failures','date':'2026-11-21','architectures':['arm64','amd64'],'actual_storage_fault_injected':False,'guest_power_cut_tested':False,'Alpha_Beta_approved':False,'full_A3_gate_closed':False,'physical_ARM64':'pending','current_ThinkPad':'pending','USB':'unchanged','product_growth_bytes':0,'document_sha256':{s:sha(Path(s)) for s in docs},'evidence_sha256':{str(s):sha(s) for s in E.glob('*.json') if s.name not in ['verified-results.json','publication-verification.json']}},indent=2)+'\n');print('CRYPT_BOUNDED_CHECKPOINT_VERIFIED')
