from pathlib import Path
import json,hashlib
E=Path('evidence/c1-r1');v=json.loads((E/'verified-results.json').read_text());assert v['C1_engineering_exit']=='passed'
paragraph='''
22 November 2026 — C1 integrated candidate with isolated test trust verified.
See docs/C1-results.txt and evidence/c1-r1/verified-results.json. Both ABIs pass
fresh private provisioning and ordinary desktop/recovery-key cold boots, five
package refusals, nine real updater trust refusals, worker-loss/concurrent-request
checks, three full trusted installs, failed-health fallback and fresh retry.
Ordinary A/B roots contain the current verifier/updater/public policy and no
fixed QA observer or preset account password. Separate QA derivatives use actual
GPT offsets; an earlier fixed-offset ARM run is an unaccepted retained pilot.
Exact source/tool/template/root/bundle/component/full-slot/data/key/fs pins are
recorded. No extra daemon/product dependency; worker64MiB/16tasks. Artifact delta
is recorded; no idle-RAM/boot-time benchmark. Isolated authority keys stay internal
outside source/HD2/builder exports; fresh untrusted construction keys cannot admit
updates. Never export QA credentials or private LUKS header backups.
C1 engineering exit passed; full A3.2 remains OPEN for C2 independent install/rescue
and C3 boot-state recovery. Full A3.3/Alpha/Beta remain OPEN for managed custody,
authenticated rotation/real fallback-rescue convergence and other existing gates.
Physical ARM64 pending; current ThinkPad/advertised Wine scope need release-image
retests. USB unchanged. Earlier x86 pointer-test failures are retained; selecting QEMU USB absolute
tablet fixes coordinate-test routing and power clicks pass on an ordinary clone.
'''
for name in ['README.md','docs/milestones.md','docs/Release-Readiness-Checklist.txt','docs/Beta-Readiness-Status-2026-11-22.txt']:
 p=Path(name);s=p.read_text();assert paragraph.strip() not in s;p.write_text(s.rstrip()+'\n\n'+paragraph)
p=Path('README.md');s=p.read_text();start=s.index('**Desktop readiness A2.1:**');end=s.index('Desktop-first platform',start);s=s[:start]+'''**Current engineering checkpoint: C1.** Integrated updater trust with isolated test
keys is verified on x86-64 and ARM64 QEMU. Ordinary private provisioning and
separate update/refusal/fallback/retry checks passed. See [C1 results](docs/C1-results.txt)
and the [readiness checklist](docs/Release-Readiness-Checklist.txt).
Alpha/Beta remain open; C2 independent install/rescue and C3 boot-state recovery
are next. Physical ARM64/current ThinkPad testing pending; USB unchanged.

'''+s[end:];p.write_text(s)
p=Path('docs/Release-Readiness-Checklist.txt');s=p.read_text().replace('checkpoint is A3.2-abtrial (22 November 2026), exact corrected updater/roots on','checkpoint is C1 (22 November 2026), integrated isolated-test-trust candidate on');s=s.replace('22 November closure-review decision: review complete, A3.2 OPEN with C1\nintegrated candidate/negative controls, C2 independent per-ABI install/rescue,\nC3 specified boot-state failure/recovery. A3.3.1 contract review is complete;\nnext A3.3.2 real verification/refusal qualification informs C1/C2. Runtime trust\nand Alpha/Beta admission remain open; no managed keys created. See dated review.','22 November current decision: C1 integrated candidate/negative controls passed;\nA3.2 remains OPEN for C2 independent per-ABI install/rescue and C3 specified\nboot-state recovery. A3.3.1 contract and A3.3.2/3 isolated rehearsals are bounded\nengineering evidence; managed custody/rotation and Alpha/Beta remain open.\nNo managed keys created. See C1-results.txt and the dated closure review.');p.write_text(s)
p=Path('docs/Beta-Readiness-Status-2026-11-22.txt');s=p.read_text().replace('Current bounded update checkpoint: A3.2-abtrial, verified x86-64 and ARM64 QEMU.\nThis closes one authenticated trial-interruption case, not the entire A3 gate.','Current bounded update checkpoint: C1, verified x86-64 and ARM64 QEMU.\nIntegrated isolated-trust candidate exit passed; full A3 release gates remain open.');s=s.replace('C1 integrated corrected candidate/affected negative controls, C2 independent','C1 integrated corrected candidate/affected negative controls PASSED; C2 independent');p.write_text(s)
p=Path('AGENTS.md');p.write_text(p.read_text().rstrip()+'''\n\nC1 integrated engineering candidate accepted: build/c1-r2-{arm64,amd64}.
See evidence/c1-r1/verified-results.json and docs/C1-results.txt. Preserve immutable
ordinary templates/roots/bundles, normal/trust runtime images, QA/private header
and all layout/bounds/UI pilots. Do not ship QA images or private credentials/
LUKS headers. GPT root offsets expand during provisioning: never use fixed template
offsets when patching a provisioned image. Initial ARM fixed-offset QA runtime is
unaccepted. No managed release or full A3.2/A3.3/Alpha/Beta closure. C2 independent
install/rescue and C3 boot-state recovery are next existing work. Physical ARM64
pending; USB unchanged. Signing authority .zuno-custody-private/c1-r1 remains
internal and outside all builder exports; no existing private key use authorized
by this milestone. For q35 coordinate automation, select the absolute USB tablet
with supported QEMU mouse_set and verify query-mice; default PS/2 selection caused
stalled clicks. QMP input-send-event device names a display, not a HID target;
passing the tablet ID caused an unaccepted QEMU control abort. See the corrected
scripts/run-c1-pointer-r2.py and evidence/c1-r1/pointer-conclusion.json. Fresh untrusted construction key is not an admission anchor.\n''')
paths=['trust/main.cpp','updates-c1-r1/src/main.rs','installer/src/main.rs','provisioning/main.cpp','scripts/clone-c1-QA-r3.py','scripts/run-c1-normal-r3.py','scripts/run-c1-updates-r1.py','scripts/audit-c1-images-r1.py','scripts/audit-c1-components-r1.py','scripts/audit-c1-state-r1.py','tests/c1-r1/admission.sh','tests/c1-r1/agent.sh','docs/C1-results.txt','AGENTS.md','README.md','docs/milestones.md','docs/Release-Readiness-Checklist.txt','docs/Beta-Readiness-Status-2026-11-22.txt']
(E/'final-consistency.json').write_text(json.dumps({'result':'verified local source/report identities','files':{p:hashlib.sha256(Path(p).read_bytes()).hexdigest() for p in paths}},indent=2)+'\n');print('C1_DOCS_RECONCILED')
