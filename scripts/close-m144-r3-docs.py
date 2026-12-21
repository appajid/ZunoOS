from pathlib import Path
import json
r=json.loads(Path('evidence/m14.4-r3/verified-results.json').read_text());assert r['status']=='M14.4 bounded compositor teardown verified'
text='''\n\nM14.4 bounded compositor teardown correctness is verified across x86-64 and
ARM64 in ten QEMU workflows. Canonical HD2 profiles:build/m144-r3-{arm64,amd64}
and matching stages. Acceptance:evidence/m14.4-r3/verified-results.json. Preserve
all immutable masters, test disks, source proofs, manifests and original paths.
R1 is an unaccepted warning/controller pilot; R2 a rejected source-layout guard
preflight. Neither replaces R3. Their files remain retained, possibly unclean
where a partial VM required stopping after its observer exited.
The new private Weston plugin explicitly owns close-fade view/deferred callback
lifetimes and reaps tracked removed surfaces before layer finalization. Original
layer diagnostics stay enabled. Package zuno-compositor-fixes0.14.4+qa3 installs
module plus service override; original system module is retained unchanged. New
plugin source:compositor/patch-teardown-m144-r3.py, from a baseline recompiled
byte-identically before patch. Exact files/diffs/all-source hashes retained.
Sixteen inherited project ELFs, kernel, signed drivers, normal initrd and Rust
updater remain M14.3-identical; new plugin is an explicit native exception.
Native GUI/file-grant/private-mode checks, repeated/minimized/near-close/locked
restarts, wrong-password denial/correct unlock, resource budgets, recovery,
signed update/fallback/refusal and independent disk/payload/source audits pass.
No layer-finalization warning in accepted runs; no general leak-free or memory-
safety certification. No new resident daemon. RuntimeDirectoryPreserve=yes and
same-UID/bus policy limits remain. Physical ARM64/current ThinkPad M14 tests,
production trust/QA removal and overall M14 release remain pending. USB unchanged.
No new Windows/macOS/mobile/physical suspend qualification. See M14.4-results.txt
and HD2 releases/M14.4 for verified scope and source/evidence publication.
'''
for name in ['AGENTS.md','docs/milestones.md']:
 p=Path(name);s=p.read_text();assert 'M14.4 bounded compositor teardown correctness is verified' not in s;p.write_text(s+text)
p=Path('README.md');p.write_text(p.read_text()+'''\n\n## M14.4 compositor lifecycle cleanup\n\nTen QEMU workflows passed across x86-64 and ARM64. Close-fade resources are\ncleaned before layer teardown; active, minimized, near-close and locked restarts\nwork without the inherited finalization warning. No new background daemon.\n[Verified report](docs/M14.4-results.txt). Physical ARM64 and production release\nremain pending; USB unchanged.\n''')
p=Path('docs/M14-release-review.txt');p.write_text(p.read_text()+'''\nM14.4 closes the inherited compositor layer-finalization warning for the bounded\nQEMU workflows. Existing close-fade view and deferred callback ownership are\nfixed; the diagnostic remains enabled. Active/minimized/near-close/locked\nrestart, private runtime, wrong-password denial, signed upgrade/fallback and\nresource gates pass on x86-64/ARM64. The original system module is retained,\nwith a separately versioned private patched module explicitly mapped. This\ndoes not close full session lifetime, production trust/QA removal, longer-soak\nor physical ARM64/current ThinkPad gates. See M14.4-results.txt; overall M14\nproduction release review remains open.\n''')
p=Path('docs/M14.4-reproduction.txt');p.write_text(p.read_text().replace('M14.4 reproduction — candidates until final verified-results.json exists','M14.4 reproduction — accepted bounded QEMU profile'))

p=Path('docs/M14-QEMU-Recovery-Guide.txt');p.write_text(p.read_text()+'\nM14.4 bounded QEMU recovery qualification\nCurrent candidates:HD2 build/m144-r3-{arm64,amd64}. Recovery-key boot, signed\nupgrade, unhealthy-B fallback and signature refusal are requalified on both.\nUse a fresh mode0600 clone, not an immutable accepted image. Kernel/drivers and\nencrypted state protocol stay unchanged; each healthy slot explicitly loads the\nprivate compositor module and retains M14.3 owner-only runtime folders. A locked\ncompositor restart remains locked and requires real PAM success. Expected failed\nendpoint binding is a controlled QA test; do not widen runtime permissions.\nM14.2 pending/interruption rules still apply. See M14.4-results.txt and\nM14.4-reproduction.txt. Physical ARM64/current ThinkPad M14 remain pending;\nthese instructions do not authorize real-disk repair or USB replacement.\n')
