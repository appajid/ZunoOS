from pathlib import Path
import json
r=json.loads(Path('evidence/m14.6-r3/verified-results.json').read_text());assert r['status']=='M14.6 bounded desktop bus policy verified'
t='''

M14.6 bounded app desktop message-bus policy verified across x86-64/ARM64 in
ten QEMU workflows. Canonical HD2 profiles:build/m146-r3-{arm64,amd64} and stages.
Acceptance:evidence/m14.6-r3/verified-results.json. R1 policy and R2 QA discovery pilots are unaccepted and retained. Preserve masters, case disks,
bundles, manifests and original backing paths. Architecture-all config package
zuno-session-bus-policy0.14.6+qa2 restricts app notification methods and explicitly
refuses monitoring, activation-environment mutation, daemon reload and eavesdrop.
Actual app/desktop bus matrices verify notification/discovery availability,
trusted closing and explicit app denials via public and unique service names;
bus PID stays unchanged. All seventeen inherited project ELFs, kernel, initrd,
drivers and updater remain M14.5-identical; no new resident process.
Inherited GUI/private-runtime/stop/locked crash/PAM/resource and recovery/update/
fallback/signature-refusal workflows pass with independent stopped-disk/component/
source audits and two complete artifact readbacks. This does not solve notification
replacement-ID ownership or same-UID app isolation, change accessibility bus
policy, certify general bus confidentiality or full login-manager lifetime.
Development trust, synthetic credentials and privileged QA fixtures remain.
Production M14 release, QA removal, physical ARM64/current ThinkPad pending;
USB unchanged. No new Windows/macOS/mobile/hardware/physical suspend qualification.
See docs/M14.6-results.txt and HD2 releases/M14.6 for scope and publication checks.
'''
for n in ['AGENTS.md','docs/milestones.md','docs/M14-release-review.txt']:
 p=Path(n);s=p.read_text();assert 'M14.6 bounded app desktop message-bus policy verified' not in s;p.write_text(s+t)
p=Path('README.md');p.write_text(p.read_text()+'''\n\n## M14.6 desktop bus policy\n\nApp notification/discovery availability and refused trusted-control requests are\nqualified on x86-64/ARM64 QEMU, retaining the M14.5 lifecycle checks and small\nfootprint. [Verified report](docs/M14.6-results.txt). Overall production release\nand physical ARM64 remain pending; USB unchanged.\n''')
p=Path('docs/M14-QEMU-Recovery-Guide.txt');p.write_text(p.read_text()+'''\nM14.6: use fresh 0600 copies of HD2 build/m146-r3-{arm64,amd64}; never alter\naccepted masters. Bounded recovery/update/fallback/signature-refusal workflows\nare requalified. App desktop-bus controls are intentionally restricted; do not\nwiden permissions to work around a refusal. Existing guard/PAM and pending\nupdate rules remain. Physical ARM64/current ThinkPad M14 pending; USB unchanged.\n''')
