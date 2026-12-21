from pathlib import Path
import json
E=Path('evidence/a3.2-r2')
for a in ['arm64','amd64']:
 for m in ['cut','retry','normal','cold']:assert json.loads((E/(a+'-'+m+'-runtime.json')).read_text())['result']=='verified'
 for c in ['installed','normal']:assert json.loads((E/(a+'-'+c+'-state.json')).read_text())['matching_private_header_metadata']
for n in ['artifact-verification.json','image-identity.json']:assert json.loads((E/n).read_text())['result']=='verified'
assert json.loads((E/'compiler-final-clean.json').read_text())['root_readonly_e2fsck_exit']==0
paragraph='''

A3.2 bounded installer packaging/atomic publication — 20 November 2026
Verified eight QEMU workflows across x86-64/ARM64: late prepublication stop,
artifact-preserving refusal/fresh retry and ordinary/cold keyboard desktop boots.
Earlier two checkpoints per ABI are paused snapshots, not actual power cuts.
C++ preflight refuses partial/header conflicts; Rust writes private .partial and
exclusively publishes the held inode after clean finalization. No desktop root
change or new resident service. Ten native Rust tests/ABI, HD2 publication probes,
terminal/package negatives, stopped-state/fsck/key/header audits, Root A/GPT and
full immutable artifact readbacks pass. Final profiles: HD2 build/a32-r2-*;
canonical evidence/a3.2-r2/verified-results.json. Preserve all partials, snapshots,
failed R1 c_char build, auditor probe and compiler terminal-recovery evidence.
The idle compiler terminal pilot was SIGTERM-stopped before audits, journal replayed;
final root check ran mounted read-only and final container check stopped/clean.
Tools packages remain unsigned engineering inventories; private credentials,
headers and keys excluded from HD2/releases/A3.2 source/evidence publication.
Full A3 remains OPEN: next expand the interruption/update/rollback matrix, then
separately scope A3.3 trust/custody. A2 sleep/authorization and pointer/input gates,
physical ARM64/current ThinkPad and Alpha/Beta admission remain OPEN. USB unchanged.
See docs/A3.2-results.txt and A3.2-remaining-matrix.txt; no hardware power-loss claim.
'''
for name in ['README.md','AGENTS.md','docs/milestones.md','docs/Release-Readiness-Checklist.txt','docs/A3-plan.txt']:
 p=Path(name);assert 'A3.2 bounded installer packaging/atomic publication —' not in p.read_text();p.write_text(p.read_text()+paragraph)
p=Path('docs/A3.2-plan.txt');p.write_text(p.read_text().replace('In progress. Preserve every historical image and use new HD2 profiles.','Bounded checkpoint verified; canonical evidence/a3.2-r2/verified-results.json.\nFull A3 remains open. Preserve every historical image and use new HD2 profiles.'))
p=Path('docs/A3.2-results.txt');s=p.read_text().replace('STATUS: VERIFICATION IN PROGRESS; acceptance requires verified-results.json.','STATUS: VERIFIED bounded checkpoint; evidence/a3.2-r2/verified-results.json.\nEight target QEMU workflows, six checkpoint audits, four stopped-state audits,\nfour Root A/GPT readbacks and final artifact checks passed. Full A3 stays open.');s=s.replace('The final .img name must remain absent','The final .img name remained absent').replace('Retry must refuse','Retry refused').replace('leave its full SHA unchanged, and complete a fresh name','left its full SHA unchanged, and completed a fresh name').replace('Ordinary and cold desktop workflows must pass on both architectures:','Ordinary and cold desktop workflows passed on both architectures:');p.write_text(s)
print('A32_VERIFIED_DOCUMENTS_UPDATED')
