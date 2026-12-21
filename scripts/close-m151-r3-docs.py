from pathlib import Path
import json
r=json.loads(Path('evidence/m15.1-r3/verified-results.json').read_text());assert r['status']=='M15.1 polished native skins verified'
s='''

M15.1 polished native skins verified on x86-64/ARM64 in sixteen QEMU workflows.
Canonical HD2 build/m151-r3-{arm64,amd64} and matching stages; acceptance:
evidence/m15.1-r3/verified-results.json. Preserve immutable masters/cases/cold
reboot chains/bundles/tools/source and original paths. R1 ARM native contrast
preflight rejected/retained; R1 pre-runtime candidate rejected for Audio fill
contrast. R2 first ARM runtime rejected a UID/GID mix-up in the strict capsule
check. R3 fixes group988, independently attests baseline accounts and reruns
fresh profiles with no gate or budget relaxed. Final source R4 preflight both ABIs accepted on fresh R2 profiles.
Shared light/dark palette, rounded panels, original vector Home/dock icons and
static wallpaper; native Settings/picker/notifications/lock follow scheme.
Private exact preferences persist; one-byte0640 volatile capsule shares only
colour via existing bus directory with bounded validation/two explicit unit
overrides. No personal access widened, no new daemon/dependency/blur/timer.
Three C++ roles/sample/manifests change; eight other project ELFs, Rust controls,
kernel/drivers/normal initrd/updater and existing security policy retained.
Native contrast/all-page/capsule/inherited tests, real GUI scheme/persistence,
full regression/update/refusal/resource/source/config/ELF/stopped-disk audits,
original screenshots, full double readbacks/freeze and clean compiler/container
check verified. Diagnostic resource scope only, not clean-boot/hardware/speed
benchmark. See docs/M15.1-results.txt/reproduction and HD2 releases/M15.1.
Physical ARM64/current ThinkPad pending; USB unchanged. Alpha packaging and
production trust/credentials/ordinary A-side install/full login lifecycle remain
open. No new Windows/macOS/mobile/physical suspend qualification.
'''
for n in ['AGENTS.md','docs/milestones.md','docs/M14-release-review.txt']:
 p=Path(n);assert 'M15.1 polished native skins verified' not in p.read_text();p.write_text(p.read_text()+s)
p=Path('README.md');p.write_text(p.read_text()+'\n## M15.1 native skins\n\nZuno Light/Dark desktop polish verified in sixteen x86-64/ARM64 QEMU flows.\n[Results](docs/M15.1-results.txt). Physical ARM64 and alpha/production release pending; USB unchanged.\n')
