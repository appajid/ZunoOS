from pathlib import Path
import json
r=json.loads(Path('evidence/m14.9-r1/verified-results.json').read_text());assert r['status']=='M14.9 observer-free candidate boot and persistence verified'
t='''\n\nM14.9 observer-free candidate boot and persistence verified on x86-64/ARM64.
Canonical HD2 build/m149-r1-{arm64,amd64}/candidate.img and fallback.img;
acceptance evidence/m14.9-r1/verified-results.json. Preserve both linked reboot
chains, full initial clone provenance and all earlier masters/backing paths.
Ten ordinary normal-initrd workflows attach no host shares or observer: healthy
B first/save/cold/recovery-key boots, unhealthy B -> healthy A fallback/save and
A cold reboot per ABI. Actual GUI text reopens, slot/version/request snapshots,
no polling, Settings/window/grant/PAM and native shutdown checks pass.
Candidates were staged during accepted M14.8 diagnostic runs; this closes bounded
observer-free candidate boot/recovery/persistence coverage, not fully ordinary
A-side installation/migration. Only cloned boot/trial configuration and empty
QA mountpoint change before runtime. Initial audit expectation omitted the normal .recent-files metadata created by
native preview. Preserve R1 failed audit/log/exit1; separate R2 recipes validate
its exact bytes/mode/owner and rerun all stopped-disk audits. Runtime profiles
and frozen runtime inputs remain unchanged and accepted; audit-inputs-r2 hashes
the corrected gate. See docs/M14.9-audit-correction.txt.
No product source, root, native executable,
normal initrd, kernel, driver, policy or dependency change. Zero product growth;
no new daemon. System retains its M14.8 development label. Prior native/resource
proofs inherited through exact payload identity, not a new performance benchmark.
Read-only complete user-tree/credential/identity/receipt/GPT/slot/normal-boot
checks, original screenshot review, two complete image reads/freeze and clean
compiler/container check precede acceptance. See docs/M14.9-results.txt and
reproduction; local source/evidence publication releases/M14.9.
Overall production release/trust/credentials/verified boot, full login lifetime,
same-UID/traffic confidentiality and uninstrumented A-side installation remain
open. Physical ARM64/current ThinkPad M14 pending; USB unchanged. No new Windows,
macOS, mobile, hardware/suspend, physical power-loss or speed qualification.
'''
for n in ['AGENTS.md','docs/milestones.md','docs/M14-release-review.txt']:
 p=Path(n);s=p.read_text();assert 'M14.9 observer-free candidate boot and persistence verified on' not in s;p.write_text(s+t)
p=Path('README.md');p.write_text(p.read_text()+'''\n\n## M14.9 ordinary candidate boot and persistence\n\nUnchanged native payloads pass ordinary slot-B/recovery and failed-B-to-A
fallback with real rebooted file-persistence chains in QEMU on both architectures.
[Verified report](docs/M14.9-results.txt). Physical ARM64 and production release
remain pending; A-side installation was staged during prior diagnostic tests.\n''')
