from pathlib import Path
import json
v=json.loads(Path('evidence/a3.3.2-r1/verified-results.json').read_text());assert v['status']=='verified bounded A3.3.2 isolated trust qualification'
blocks={
'AGENTS.md':'''\n\nA3.3.2 isolated trust qualification accepted in its bounded QA scope: see
`evidence/a3.3.2-r1/verified-results.json` and `docs/A3.3.2-results.txt`.
Preserve `build/a332-r1-{arm64,amd64}/root-qa-r3.squashfs` and `trust.img`,
public fixture/policy folders, native binaries and source/log histories.
Earlier root-qa/root-qa-r2, partial runtime/qualified images and failed ARM
qualified run are retained superseded QA fixtures, never accepted masters.
New private qualification PKI is internal only; never export it or enroll it
into shipping roots. Existing development keys remain unchanged. Both ABIs
have53 native preflight and67 QEMU checks,11 actual install refusals each,
then two healthy A boots/GUI/state/slot/GPT audits. Fake positive payloads are
verify-only, never installed. No new shipping service/root or USB update.
This is NOT managed release trust or full A3.3/Alpha/Beta closure. T14 shipping
worker/concurrency trust integration remains open with C1; T15–T18 require
custody/rotation/both-slot/fallback/rescue work. Next A3.3.3. Physical ARM64 pending.
''',
'README.md':'''\n\nA3.3.2 isolated trust qualification (22 November 2026): verified native and
QEMU verification/refusal checks on both ABIs, with unchanged slots, boot
selection and saved files. See [results](docs/A3.3.2-results.txt). Test keys
remain isolated; shipping trust, custody/rotation and integrated admission
remain open. Physical ARM64, Alpha and Beta remain pending.
''',
'docs/milestones.md':'''\n\nA3.3.2: bounded isolated trust qualification verified on x86-64 and ARM64 QEMU.
53 native preflight and67 QEMU checks per ABI; no fake positive payload install.
See A3.3.2-results.txt. Full A3.3 remains open: A3.3.3 custody/rotation, T14
integrated worker/concurrency admission and C1/C2 both-slot/install/rescue checks.
Physical ARM64 stays pending; no Alpha/Beta readiness promotion.
''',
'docs/Release-Readiness-Checklist.txt':'''\n\n22 November 2026 — A3.3.2 qualification update
PASS (bounded): isolated test PKI, real CMS/RAUC verification/refusal on both QEMU
ABIs, actual negative install slot/activation protection, ordinary GUI/state
regression, independent stopped-image audits and public export verification.
OPEN: managed key custody and rotation; T14 shipping admission worker/concurrency;
C1/C2 integrated both-slot installer/updater/rescue trust; remaining A2/A4/A5/A6
and closed-Beta gates. QA results do not approve Alpha/Beta. Physical ARM64 pending.
''',
'docs/Beta-Readiness-Status-2026-11-22.txt':'''\n\nA3.3.2 update: isolated signature verification and refusal qualification passed
on x86-64 and ARM64 QEMU. No managed release keys, shipping trust changes or Beta
approval. Next A3.3.3 custody/rotation rehearsal and integrated C1/C2 admission,
including T14 worker/concurrency behavior. Existing finite release gates remain.
Physical ARM64 stays pending; an explicitly x86-only Beta need not claim ARM hardware.
'''}
for name,block in blocks.items():
 p=Path(name);s=p.read_text()
 if block.strip() not in s:p.write_text(s+block)
print('A332_ROADMAP_UPDATED')
