from pathlib import Path
import hashlib,json
E=Path('evidence/a3.2-copy-r1')
def r(n):return json.loads((E/n).read_text())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
for a in ['arm64','amd64']:
 for m in ['cut','retry','normal','cold']:assert r(a+'-'+m+'-runtime.json')['result']=='verified'
 assert r(a+'-cut-runtime.json')['actual_power_cut'] and not r(a+'-cut-runtime.json')['clean_shutdown']
 assert r(a+'-artifact-verification.json')['partial_unchanged'] and r(a+'-partial-audit.json')['final_header_absent']
 for c in ['installed','normal']:
  assert r(a+'-'+c+'-state.json')['matching_private_header_metadata']
  env=dict(x.split('=',1) for x in (E/(a+'-'+c+'-grubenv.txt')).read_text().splitlines());assert env['A_OK']=='1' and env['A_TRY']=='0'
assert r('image-identity.json')['result']=='verified' and r('compiler-final-clean.json')['loops_detached']
assert 'No errors were found' in (E/'compiler-container-check.txt').read_text()
text='''

A3.2-copy controlled mid-copy VM stop — 21 November 2026
Verified eight QEMU workflows on x86-64/ARM64: actual guest stop after 16 MiB
real writes to a partial image, same-name refusal/fresh retry and ordinary/cold
keyboard desktop boots. Final/header/complete receipt absent at cut; full partial
SHA preserved through retry/readback. Four read-only state/fsck/key/header audits,
partial-prefix/privacy audits and four Root A/GPT checks pass. Exact A3.2-space
product tools/packages reused; no product/root/service growth. QA-only gate is
absent from fresh retry/normal root/packages. No physical cache power-loss claim.
New HD2 profiles build/a32copy-r1-*; evidence/a3.2-copy-r1/verified-results.json;
report/source/evidence releases/A3.2-copy. Preserve cut stages (may be unclean),
partials and all previous identities. Private credentials/headers/keys excluded.
Other encryption/key/header/state/post-link failures, update/rollback, production
trust, A2 input/sleep, physical ARM64/current ThinkPad and Alpha/Beta remain open.
USB unchanged. See A3.2-copy-results.txt for bounded scope.
'''
for name in ['AGENTS.md','README.md','docs/milestones.md','docs/Release-Readiness-Checklist.txt','docs/A3-plan.txt','docs/A3.2-remaining-matrix.txt']:
 p=Path(name);assert 'A3.2-copy controlled mid-copy VM stop —' not in p.read_text();p.write_text(p.read_text()+text)
p=Path('docs/A3.2-copy-results.txt');p.write_text(p.read_text().replace('STATUS: IN PROGRESS; acceptance requires verified-results.json.','STATUS: VERIFIED bounded checkpoint; evidence/a3.2-copy-r1/verified-results.json.\nEight QEMU workflows, four read-only state audits, two partial audits, four\nRoot A/GPT checks and six principal-image readbacks passed.'))
p=Path('docs/A3.2-copy-plan.txt');p.write_text(p.read_text().replace('(in progress)','(bounded checkpoint verified)'))
docs=['AGENTS.md','README.md','docs/milestones.md','docs/Release-Readiness-Checklist.txt','docs/A3-plan.txt','docs/A3.2-remaining-matrix.txt']+['docs/A3.2-copy-'+n+'.txt' for n in ['results','plan','reproduction','operator-guide']]
sources=list(Path('scripts').glob('*a32copy*'))+list(Path('tests/a32copy').glob('*'));(E/'source-identity.json').write_text(json.dumps({str(p):sha(p) for p in sources if p.is_file()},indent=2)+'\n')
out={'status':'verified bounded A3.2-copy actual copying interruption','date':'2026-11-21','architectures':['arm64','amd64'],'physical_power_loss_tested':False,'Alpha_Beta_approved':False,'full_A3_gate_closed':False,'physical_ARM64':'pending','current_ThinkPad':'pending','USB':'unchanged','product_growth_bytes':0,'document_sha256':{p:sha(Path(p)) for p in docs},'evidence_sha256':{str(p):sha(p) for p in E.glob('*.json') if p.name not in ['verified-results.json','publication-verification.json']}}
p=E/'verified-results.json';assert not p.exists();p.write_text(json.dumps(out,indent=2)+'\n');print('COPY_BOUNDED_CHECKPOINT_VERIFIED')
