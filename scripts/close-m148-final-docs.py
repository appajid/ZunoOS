from pathlib import Path
import json
r=json.loads(Path('evidence/m14.8-r1/verified-results.json').read_text());assert r['status']=='M14.8 native System snapshots verified'
t='''\n\nM14.8 native System snapshots verified on x86-64/ARM64 in fourteen fresh QEMU
workflows. Canonical HD2 build/m148-r1-{arm64,amd64} and matching stages;
evidence/m14.8-r1/verified-results.json. Preserve all masters/cases/backing paths.
C++ Home/F12 System page shows architecture/kernel/version/booted slot, explicit
memory snapshot and last update-request state through the existing Rust controls
broker. No polling/new resident daemon; request state is not restart approval.
Four native ELF paths intentionally changed (three desktop roles and controls),
plus sample copy and two hash manifests. Seven retained project ELFs, kernel,
drivers, updater, normal initrd and existing policies remain M14.7-identical.
Native protocol/UI/error/draft/palette preflights and actual GUI/peer boundaries
pass on both ABIs. Ordinary boots remain independent of test observers/shares;
separate diagnostic regression coverage and bounded external RAM tools retained.
Root/native size, ELF protections, diagnostic RAM/CPU budgets, stopped-disk and
compiled-source audits, reviewed screenshots, full double artifact reads/freeze,
clean compiler shutdown/container check and local publication readback verified.
See docs/M14.8-results.txt and reproduction. Overall M14 production release,
production credentials/trust, uninstrumented candidate-B migration and full login
lifetime remain open. Physical ARM64/current ThinkPad M14 pending; USB unchanged.
No new Windows/macOS/mobile/physical suspend qualification.
'''
for n in ['AGENTS.md','docs/milestones.md','docs/M14-release-review.txt']:
 p=Path(n);s=p.read_text();assert 'M14.8 native System snapshots verified on' not in s;p.write_text(s+t)
p=Path('README.md');p.write_text(p.read_text()+'''\n\n## M14.8 System details\n\nHome/F12 opens native System details with on-demand memory and update-request
snapshots. Both architectures verified in QEMU, within fixed footprint budgets.
[Verified report](docs/M14.8-results.txt). Physical ARM64 and production release
remain pending.\n''')
