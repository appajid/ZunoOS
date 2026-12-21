from pathlib import Path
import json,hashlib
E=Path('evidence/a3.2-space-r1')
def read(n):return json.loads((E/n).read_text())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
for a in ['arm64','amd64']:
 for mode in ['failure','retry','normal','cold']:assert read(a+'-'+mode+'-runtime.json')['result']=='verified'
 assert read(a+'-artifact-verification.json')['failed_container_unchanged']
 assert read(a+'-failure-state.json')['no_final_header_or_fillers']
 for c in ['installed','normal']:
  r=read(a+'-'+c+'-state.json');assert r['result']=='verified' and r['matching_private_header_metadata']
  env=dict(l.split('=',1) for l in (E/(a+'-'+c+'-grubenv.txt')).read_text().splitlines());assert env['A_OK']=='1' and env['A_TRY']=='0'
 assert read(a+'-frontend-pty-core.json')['result']=='verified' and read(a+'-frontend-conflicts.json')['result']=='verified'
 assert '10 passed' in (E/(a+'-native-build.log')).read_text()
 assert len(read('package-verification.json')[a]['negative_cases'])==5
assert read('image-identity.json')['result']=='verified'
assert read('lowspace-order-verification.json')['result']=='verified'
assert read('tool-audit.json')['result']=='verified'
assert read('compiler-final-clean.json')['loops_detached']
assert 'No errors were found' in (E/'compiler-container-check.txt').read_text()
paragraph='''

A3.2-space low-space / copying ENOSPC checkpoint — 20 November 2026
Verified bounded failure/refusal/fresh retry and ordinary/cold desktop tests on
x86-64/ARM64 QEMU. C++ space refusal now precedes password prompts; independent
Rust space refusal precedes source hashing and secret consumption. A real capped
ext4 target returned kernel ENOSPC during copying after simulated competing
allocation. No final/header was published, private partial was preserved and
same-name reuse refused; fresh retries with ordinary tools succeeded. Principal
images/state/key/header/fsck/Root A/GPT/readback audits pass. Desktop root unchanged,
no new resident service; frontend grows 4 KiB per ABI, backend file sizes unchanged.
HD2 profiles build/a32space-r1-*; evidence/a3.2-space-r1/verified-results.json;
local report/tools/source/evidence releases/A3.2-space. Preserve all fixtures and
older A3.2 identities. QA hooks stay out of packages/normal root; private credentials,
headers and keys excluded. This tests exhaustion, not power cuts. Full A3 remains
open: actual copy cuts, key/header/state/post-link errors, update/rollback and trust
need further increments. A2 input/sleep/authorization, physical ARM64/current
ThinkPad and Alpha/Beta admission remain open. USB unchanged.
'''
for name in ['README.md','AGENTS.md','docs/milestones.md','docs/Release-Readiness-Checklist.txt','docs/A3-plan.txt','docs/A3.2-remaining-matrix.txt']:
 p=Path(name);assert 'A3.2-space low-space / copying ENOSPC checkpoint —' not in p.read_text();p.write_text(p.read_text()+paragraph)
p=Path('docs/A3.2-space-results.txt');p.write_text(p.read_text().replace('STATUS: IN PROGRESS; no acceptance until verified-results.json is written.','STATUS: VERIFIED bounded checkpoint; evidence/a3.2-space-r1/verified-results.json.\nEight target QEMU workflows, native/PTY/package regressions, six read-only state/\nfilesystem audits, four Root A/GPT checks and primary-image readbacks passed.'))
p=Path('docs/A3.2-space-plan.txt');p.write_text(p.read_text().replace('(in progress)','(bounded checkpoint verified)'))
docs=['docs/A3.2-space-results.txt','docs/A3.2-space-plan.txt','docs/A3.2-space-operator-guide.txt','docs/A3.2-space-reproduction.txt','docs/A3.2-remaining-matrix.txt','docs/A3-plan.txt','docs/Release-Readiness-Checklist.txt','docs/milestones.md','README.md','AGENTS.md']
sources=list(Path('scripts').glob('*a32space*'))+list(Path('tests/a32space').glob('*'))+[Path('installer/src/main.rs'),Path('provisioning/main.cpp'),Path('provisioning/README.txt')]
(E/'source-identity.json').write_text(json.dumps({str(p):sha(p) for p in sources if p.is_file()},indent=2)+'\n')
out={'status':'verified bounded A3.2-space low-space and ENOSPC handling','date':'2026-11-20','architectures':['arm64','amd64'],'canonical_profiles':[str(Path('build/a32space-r1-'+a).resolve()) for a in ['arm64','amd64']],'runtime_matrix':{a:{m:read(a+'-'+m+'-runtime.json') for m in ['failure','retry','normal','cold']} for a in ['arm64','amd64']},'scope':'low-space refusal before prompts/hash, actual kernel ENOSPC during copy after space consumption, preserved target, fresh retry, ordinary/cold keyboard desktop; not power-cut testing','Alpha_Beta_approved':False,'full_A3_gate_closed':False,'physical_ARM64':'pending','current_ThinkPad':'pending','USB':'unchanged','unsigned_engineering_inventory':True,'document_sha256':{p:sha(Path(p)) for p in docs},'evidence_sha256':{str(p):sha(p) for p in E.glob('*.json') if p.name not in ['verified-results.json','publication-verification.json']}}
p=E/'verified-results.json';assert not p.exists();p.write_text(json.dumps(out,indent=2)+'\n');print('SPACE_BOUNDED_CHECKPOINT_VERIFIED')
