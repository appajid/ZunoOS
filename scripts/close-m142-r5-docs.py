from pathlib import Path
import json,os
r=json.loads(Path('evidence/m14.2-r5/verified-results.json').read_text());assert r['status']=='M14.2 bounded slow-install lifecycle verified'
summary='''\n\nM14.2 bounded slow-install lifecycle verified in sixteen QEMU workflows across
x86-64/ARM64. Canonical candidates: HD2 build/m142-r5-{arm64,amd64} and matching
stage folders; acceptance evidence/m14.2-r5/verified-results.json. Preserve all
masters, case images, stage roots, manifests and original paths. R1/R2/R3/R4 are
unaccepted preflights, retained; R1 ARM child completed/unmounted before its
coordinator was stopped, R2 compiled only. R3 is a pre-runtime service-query failure review; its waiting
coordinators were stopped, payload child allowed to finish naturally. R4 fails
closed on uncertain worker queries. R4 ordinary update exercised real pending
but its legacy synchronous driver could not consume it. R5 uses byte-identical
R4 OS inputs with a pending-aware controller; no timeout/budget is raised.
Canonical Rust source updates-m142-r4.
An on-demand worker retains installation ownership beyond a 180-second caller
notification window (pending=75), refuses overlapping work and uses request-specific
atomic receipts. Real RAUC stall/continuation, worker loss/retry and stale-ready
receipt regression tests passed on both architectures, with private data intact.
The forced install-client kill is removed; a disk can remain pending indefinitely.
This is bounded lifecycle correctness, not a universal install-duration or heavy-I/O
throughput qualification. No GUI update flow is introduced. QA agents, synthetic
credentials/development trust remain. Production approval, physical ARM64/current
ThinkPad remain pending; USB unchanged. Fourteen native ELF files and kernel
remain M12-identical; Rust updater changes. No new Windows/macOS or physical
suspend qualification. See docs/M14.2-results.txt; local publication releases/M14.2.
'''
for name,entry in [('AGENTS.md',summary),('docs/milestones.md',summary),('README.md','\n\n## M14.2 safe slow-update lifecycle\n\nSixteen QEMU workflows passed across x86-64 and ARM64, including real installer\nstall, safe pending status, worker interruption/retry and stale-receipt checks.\n[Verified report](docs/M14.2-results.txt). Development profiles; production and\nphysical ARM64 remain pending.\n'),('docs/M14-release-review.txt','\nM14.2 closes the bounded slow-install lifecycle correctness gate in QEMU. It\ndoes not qualify heavy-I/O throughput, arbitrary power loss, GUI updates or\nproduction trust. See M14.2-results.txt. Overall M14 release review remains open.\n'),('docs/M14-QEMU-Recovery-Guide.txt','\nM14.2 QA update commands may return pending (75) after the notification window.\nDo not treat pending/interrupted as ready or trigger an automatic reboot. The\non-demand worker owns the candidate until real completion. After worker loss,\nstatus is interrupted; retry only after RAUC is idle. This does not certify\narbitrary physical power-loss recovery. See the canonical M14.2 report.\n')]:
 p=Path(name);s=p.read_text();assert entry.strip() not in s;t=p.with_name(p.name+'.m142-tmp');t.write_text(s+entry);os.replace(t,p)
print('M142_DOCUMENTATION_CLOSED')
