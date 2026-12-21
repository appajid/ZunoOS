from pathlib import Path
import json
r=json.loads(Path('evidence/m14.5-r5/verified-results.json').read_text());assert r['status']=='M14.5 bounded service-runtime lifecycle verified'
t='''

M14.5 bounded service runtime lifecycle verified in ten QEMU workflows on
x86-64 and ARM64. Canonical HD2 profiles:build/m145-r5-{arm64,amd64} and stages.
Acceptance:evidence/m14.5-r5/verified-results.json. Preserve immutable masters,
case disks, bundles, manifests and original backing paths. R1 QA preflight and
R2/R3/R4 post-unlock input/controller diagnostics remain unaccepted and retained.
The architecture-independent zuno-session-lifecycle0.14.5+qa1 package separates
private protected lock state from disposable compositor runtime. Its active
exited guard has no resident PID. Full stop/failure removes server/app runtime;
explicit compositor restart preserves server runtime. Locked stop and intentional
SIGKILL/manual start retain lock state; unprivileged guard stop is denied and
wrong password fails before correct PAM unlock. All seventeen inherited project
ELFs, M14.4 plugin, kernel, drivers, initrd and updater remain unchanged.
Private-runtime/GUI/restart/resource/update/fallback/refusal and independent
state/GPT/slot/payload/source/package audits pass. Two complete artifact reads,
clean compiler shutdown and container check precede acceptance. No new idle
daemon. Guard lifetime is not full login-manager/PAM-session lifetime compliance;
same-UID/bus limits remain. Production trust/QA removal, overall M14, physical
ARM64/current ThinkPad M14 tests pending. USB unchanged. No new Windows/macOS,
mobile, hardware or physical suspend qualification. See docs/M14.5-results.txt
and HD2 releases/M14.5 for precise scope and publication readback.
'''
for n in ['AGENTS.md','docs/milestones.md']:
 p=Path(n);s=p.read_text();assert 'M14.5 bounded service runtime lifecycle verified' not in s;p.write_text(s+t)
p=Path('README.md');p.write_text(p.read_text()+'''\n\n## M14.5 session runtime lifecycle\n\nDisposable server/app runtime cleanup and protected lock state are qualified\nin bounded x86-64/ARM64 QEMU workflows, without a new resident daemon.\n[Verified report](docs/M14.5-results.txt). Physical ARM64 and production release\nremain pending; USB unchanged.\n''')
p=Path('docs/M14-release-review.txt');p.write_text(p.read_text()+t)
p=Path('docs/M14-QEMU-Recovery-Guide.txt');p.write_text(p.read_text()+'''\nM14.5: use fresh mode0600 clones of HD2 build/m145-r5-{arm64,amd64}; never\nmodify accepted masters. The separate session guard owns protected lock state.\nDo not stop it to recover a compositor; a locked replacement compositor must\nremain locked until valid PAM authentication. Recovery-key boot, signed update,\nunhealthy-B fallback and signature refusal are requalified in QEMU. Existing\nM14.2 pending-install rules remain. No USB or real-disk repair is authorized by\nthis guide. Physical ARM64/current ThinkPad M14 tests remain pending.\n''')
