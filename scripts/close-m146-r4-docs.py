from pathlib import Path
import json
r=json.loads(Path('evidence/m14.6-r4/verified-results.json').read_text());assert r['status']=='M14.6 bounded desktop bus policy verified'
t='''

M14.6 bounded desktop bus policy verified on x86-64/ARM64 in ten QEMU workflows.
Canonical HD2 profiles:build/m146-r4-{arm64,amd64} and stages. Acceptance:
evidence/m14.6-r4/verified-results.json. Preserve masters, cases, bundles, source,
readbacks and original paths. R1 receive-policy, R2 discovery-path and R3
connection-ownership observer pilots remain unaccepted and retained.
Config-only zuno-session-bus-policy0.14.6+qa3 explicitly allows four standard
notification methods/Peer.Ping and accessibility discovery, refusing extra
controls/monitor/environment/reload/name requests. Existing notification server
connection ownership is retained and reverified, not newly implemented. A small
new C++ QA-only held-connection client is the explicit native exception; all
seventeen inherited ELFs, kernel, drivers, initrd and updater remain M14.5-identical.
No new resident service. Eleven matrices/ABI verify normal access, exact typed
cross-connection ownership denials, and explicit bus-policy refusals through
lifecycle/slot changes. Inherited GUI/runtime/locked kill/PAM/resource/recovery/
update/fallback/signature-refusal workflows and independent disk/component/source
checks pass; two full artifact reads/freeze and clean compiler check precede
acceptance. Same-UID isolation, complete traffic confidentiality, full login
lifetime, production trust/QA removal and overall M14 remain open. Physical ARM64/
current ThinkPad M14 pending; USB unchanged. No new Windows/macOS/mobile/hardware/
physical suspend qualification. See M14.6-results.txt and HD2 releases/M14.6.
'''
for n in ['AGENTS.md','docs/milestones.md','docs/M14-release-review.txt']:
 p=Path(n);s=p.read_text();assert 'M14.6 bounded desktop bus policy verified on' not in s;p.write_text(s+t)
p=Path('README.md');p.write_text(p.read_text()+'''\n\n## M14.6 desktop bus policy\n\nExplicit app bus permissions and retained notification owner operations are\nqualified in bounded x86-64/ARM64 QEMU workflows, preserving M14.5 lifecycle\nchecks and resource gates. [Verified report](docs/M14.6-results.txt). Physical\nARM64 and production release remain pending; USB unchanged.\n''')
p=Path('docs/M14-QEMU-Recovery-Guide.txt');p.write_text(p.read_text()+'''\nM14.6: use fresh mode0600 copies of HD2 build/m146-r4-{arm64,amd64}; never\nalter accepted masters. Recovery/update/fallback/signature-refusal workflows\nare requalified. Do not widen app bus permissions to work around refused\nrequests. Notification owners retain replace/close APIs on their own connection.\nExisting guard/PAM and pending-update rules remain. Physical ARM64/current\nThinkPad M14 pending; USB unchanged.\n''')
