from pathlib import Path
import json
r=json.loads(Path('evidence/m14.7-r5/verified-results.json').read_text());assert r['status']=='M14.7 automated QA payload separation verified'
t='''

M14.7 automated QA payload separation verified on x86-64/ARM64 in fourteen main QEMU
workflows: four ordinary desktop boots plus ten explicit diagnostic workflows.
An additional controlled ARM64 pending/signature-refusal workflow verifies
explicit terminal status after the original caller window; separate external QA
tools only, no product change or additional performance claim.
Canonical HD2 build/m147-r5-{arm64,amd64} and stages; acceptance:
evidence/m14.7-r5/verified-results.json. Preserve every master/case/bundle/source
and original backing path. R1 required test-share mount failed ordinary boot;
R2 harness path mix-up refused before target launch. Both remain unaccepted,
partial artifacts retained. Some R1 build/status records and its runtime-input manifest were overwritten by R2;
original failed-boot serial/controller evidence remains. R3 input-readiness controller pilot remains unaccepted. R4 pending-signature final-status controller gap also remains unaccepted.
R5 requests final status explicitly and reruns fresh cases; R5 is the verified set.
Normal roots omit automated agents, boot-evidence units and seven dedicated QA
ELFs. Eleven retained project ELFs, production policy, kernel, drivers and normal
initrd remain M14.6-identical. Manual hardware diagnostics/keytrace remain.
Normal fstab no longer requires the host QA bundle share. Ordinary normal-initrd
boots with and without zuno.qa=1 exercise desktop/Settings/file grant/save/PAM/
native shutdown without QA shares or observer protocol. Diagnostic-only initrd
appends a conditional hook/ORDER, copies checksum-verified tools to bounded RAM,
unmounts tool share and creates a transient /run observer. Bundle share is an
explicit diagnostic-only mount. Full inherited GUI/lifecycle/bus/ownership/
recovery/update/fallback/signature refusal checks pass. Resource measurements
are instrumented diagnostic results, not ordinary-boot RAM. Root does not grow;
no new product native code or idle daemon. Read-only state/GPT/slot/boot/payload/
absence/component/source checks, reviewed screenshots, two complete artifact
reads/freeze and clean compiler/container verification precede acceptance.
Development trust, synthetic credentials/+qa package labels, uninstrumented
candidate-B qualification, full login lifetime, same-UID/traffic confidentiality
limits and overall M14 production release remain open. Physical ARM64/current
ThinkPad M14 pending; USB unchanged. No new Windows/macOS/mobile/physical suspend
qualification. See docs/M14.7-results.txt and HD2 releases/M14.7.
'''
for n in ['AGENTS.md','docs/milestones.md','docs/M14-release-review.txt']:
 p=Path(n);s=p.read_text();assert 'M14.7 automated QA payload separation verified on' not in s;p.write_text(s+t)
p=Path('README.md');p.write_text(p.read_text()+'''\n\n## M14.7 automated QA separation\n\nOrdinary desktop boots no longer require test observers or a host test share.\nSeparate diagnostic boots retain bounded x86-64/ARM64 regressions.\n[Verified report](docs/M14.7-results.txt). Physical ARM64 and production release\nremain pending; USB unchanged.\n''')
p=Path('docs/M14-QEMU-Recovery-Guide.txt');p.write_text(p.read_text()+'''\nM14.7: use fresh mode0600 copies of HD2 build/m147-r5-{arm64,amd64}, never\naccepted masters. Normal initrd/root omit automated QA. Only explicit diagnostic\nclones use observer-initrd.img plus zuno.qa=1 and read-only tools/bundle shares;\na flag alone does not activate QA. Tool tmpfs and bundle mount are separate.\nDo not add the former mandatory m9bundles fstab mount back to normal images.\nPhysical ARM64/current ThinkPad M14 pending; USB unchanged.\n''')
