from pathlib import Path
import json
ROOT=Path(__file__).resolve().parents[1]
r=json.loads((ROOT/'evidence/a1-r2/verified-results.json').read_text())
assert r['status']=='A1 release admission and ordinary baseline verified' and not r['alpha_beta_production_approved']
p=ROOT/'README.md';s=p.read_text();marker='Desktop release-readiness A1'
assert marker not in s
s=s.replace('# ZunoOS\n','# ZunoOS\n\n**Desktop release-readiness A1:** checklist/admission tooling and current ordinary\nx86-64/ARM64 QEMU baseline verified. Alpha/Beta remain blocked by the release\ngates. See [readiness checklist](docs/Release-Readiness-Checklist.txt),\n[A1 results](docs/A1-results.txt) and [next A2 scope](docs/A2-plan.txt).\nPhysical ARM64/current ThinkPad testing pending; USB unchanged.\n',1);p.write_text(s)
text='''

A1 desktop release admission and ordinary baseline — 19 November 2026
Canonical evidence: evidence/a1-r2/verified-results.json. Current guest payload
remains accepted M15.2; new HD2 build/a1-r2-{arm64,amd64} are frozen ordinary
state copies, not new root builds. Four GUI/cold-persistence workflows passed;
12 host admission tests and three focused ARM cold-start input rechecks passed.
Independent serial/command/controller/PNG/readback-record audit, actual visual
review and accepted-master identity checks passed. No new resident service or
OS bytes; no fresh RAM/boot-speed measurement. Preserve R1 failed cold-input
run, logs/screenshots and build/a1-r1-* separately. Its cause remains unproven;
R2 adds an explicit initial input-response barrier, not an OS input fix. Three
focused rechecks used the original sequence successfully; this does not close
general startup/reliability qualification.
Original roadmap M15 remains deferred mobile experiments; local M15.1/M15.2
are historical desktop labels. Readiness uses A1..A6/B1..B2. Current admission
correctly blocks qemu-alpha (8 core gates incomplete), x86-beta (10), dual-beta
(11). Fixture credentials/trust, full login/session, ordinary install/recovery,
longer soak/accessibility, compatibility scope, supply chain/operator guidance
and hardware/Alpha feedback gates remain. Next bounded scope: docs/A2-plan.txt.
Physical ARM64/current ThinkPad pending; USB unchanged. See A1-results.txt and
Release-Readiness-Checklist.txt. Publication has a separate checksum/member
readback proof at evidence/a1-r2/publication-verification.json when completed.
'''
for name in ['docs/milestones.md','docs/M14-release-review.txt']:
 p=ROOT/name;s=p.read_text();assert 'A1 desktop release admission and ordinary baseline —' not in s;p.write_text(s+text)
p=ROOT/'docs/Release-Readiness-Checklist.txt';s=p.read_text();needle='Candidate-specific gates (each must have dated, hash-pinned verification)';assert needle in s;s=s.replace(needle,'[x] A1 current ordinary QEMU baseline: four accepted desktop/persistence runs,\n    12 admission tests and three focused ARM cold-input rechecks. One earlier\n    timeout remains an unproven reliability observation; no OS input fix claimed.\n\n'+needle);p.write_text(s)
p=ROOT/'AGENTS.md';p.write_text(p.read_text()+'''

A1 canonical evidence is evidence/a1-r2/verified-results.json; bulk ordinary
case copies are build/a1-r2-{arm64,amd64}. These keep unchanged M15.2 payloads,
not new root identities. Preserve frozen disks, logs, source and checksums.
R1 build/a1-r1-* and evidence/a1-r1 are unaccepted cold-input timeout fixtures;
retain original paths and failure record. No OS input fix/root cause is claimed.
Focused build/a1-startup-r1-arm64 holds three ordinary cold clones with accepted
bounded input observations, not full desktop/hardware/soak qualification;
evidence/a1-startup-r1/results.json identifies their absolute source and hashes.
Keep all backing inputs. A1 local publication is HD2/releases/A1 with independent
publication-verification.json. Desktop A1..A6/B1..B2 are readiness gates; original
M15 mobile remains deferred. Physical ARM64/current ThinkPad pending, USB unchanged.
''')
print('A1_DOCS_RECONCILED')
