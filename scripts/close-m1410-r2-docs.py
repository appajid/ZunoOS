from pathlib import Path
import json
r=json.loads(Path('evidence/m14.10-r2/verified-results.json').read_text());assert r['status']=='M14.10 private System report export verified'
t='''\n\nM14.10 private System report export verified on x86-64/ARM64 in sixteen QEMU
workflows. Canonical HD2 build/m1410-r2-{arm64,amd64} and matching stages;
evidence/m14.10-r2/verified-results.json. Preserve all masters, case disks,
normal-plain two-boot persistence chains, tools, bundles and original paths.
R1 cold controller incorrectly expected open count1 after restored state; real
readonly grant produced count2 correctly. Preserve failed R1 profiles/logs. R2
requires restore with no grant plus a fresh count2, and reruns fresh disks;
product source unchanged, no budget raised. Canonical runtime/acceptance is R2.
System Save report [S]/pointer writes whitelisted <=2KiB private text snapshots
in Personal with fixed 001..128 names, no overwrite or symlink following.
Invalid/pending snapshots refuse export; Files draft/location preserved. Real
partial-write failure cleanup, modes/ownership, exact contents/privacy,
exhaustion, keyboard/pointer and cold reopening verified. No new daemon or
dependency. Four native paths change (C++ three roles, Rust profile marker),
sample copy/two hash manifests; seven other project ELFs, kernel, drivers,
normal initrd, updater/security policy unchanged. ARM preflight R1 and fresh
x86 R2 match final source; x86 R1 copied a transient log label and remains an
unaccepted pre-payload preflight, retained with provenance note.
Ordinary boots attach no QA share/observer; separate diagnostic regressions
retain GUI/PAM/endpoint/lifecycle/bus/ownership/recovery/update/fallback/refusal.
Diagnostic resources sampled after export, within fixed budgets; no new clean-
boot RAM or boot-speed/hardware benchmark. Exact stopped-disk/report/recent/
state/GPT/slot/boot/payload/source/ELF checks, reviewed screenshots, two full
artifact reads/freeze, clean compiler/container and local publication verified.
See docs/M14.10-results.txt/reproduction and HD2 releases/M14.10. Physical ARM64/
current ThinkPad M14 pending; USB unchanged. Production trust/credentials/
verified boot/full login lifecycle/ordinary A-side install and general same-UID
isolation remain open. No new Windows/macOS/mobile/physical suspend claim.
'''
for n in ['AGENTS.md','docs/milestones.md','docs/M14-release-review.txt']:
 p=Path(n);s=p.read_text();assert 'M14.10 private System report export verified on' not in s;p.write_text(s+t)
p=Path('README.md');p.write_text(p.read_text()+'''\n\n## M14.10 private System reports\n\nSave a private System snapshot from the native desktop. Export/reopen/cold
persistence and existing regressions verified on both QEMU architectures.
[Verified report](docs/M14.10-results.txt). Physical ARM64 and production release
remain pending.\n''')
