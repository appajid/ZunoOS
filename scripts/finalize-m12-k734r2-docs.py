#!/usr/bin/env python3
from pathlib import Path
import json
E=Path('evidence/m12-k734r2');r=json.loads((E/'verified-results.json').read_text());assert r['status']=='M12 Linux 7.3.4 QEMU installer/encrypted-state qualification verified'
x=r['results']['amd64']['resources'];a=r['results']['arm64']['resources']
summary=f'''M12 (16 November 2026): installer/encrypted-state qualification passed on
x86-64 BIOS and ARM64 EFI QEMU using Linux 7.3.4-zuno-m12. This is a native-only,
regular-file virtual-disk installer prototype, not a physical/production release.
Two unique installs and seven refusal cases per target; real user/recovery/wrong
key boots, new-password PAM unlock, signed B update, failed-B fallback, prompt
interruption/recovery and modified-signature rejection passed. Native GUI data,
paths/types/content hashes and mode/UID/GID fields were independently checked.
Header destruction/restoration passed on isolated clones. Native binaries and
54 reused source files match accepted M11; new Rust installer is under 512 KiB.
Settled RAM: x64 {x['m12_median_mib']:.2f} MiB (control {x['control_median_mib']:.2f}); ARM64
{a['m12_median_mib']:.2f} MiB (control {a['control_median_mib']:.2f}). Quiet CPU/resource and root
footprint budgets passed. Native C++ desktop bytes unchanged. Optional Wine and
translation are excluded; M11 compatibility profiles retain their own results.
Physical ARM64 and physical M12 ThinkPad installation remain pending; USB unchanged.
See M12-results.txt, M12-reproduction.txt and evidence/m12-k734r2/verified-results.json.
'''
p=Path('docs/milestones.md');s=p.read_text();assert 'M12 (16 November 2026)' not in s;p.write_text(s+'\n\n'+summary)
p=Path('README.md');s=p.read_text();old='''M10.1 passes the documented Files/Settings/Activity and reboot workflows in
x86-64 and ARM64 QEMU. M10 remains in progress: authenticated lock, application
notifications, broader input/accessibility/scaling and signed-slot integration
are open. See [M10 report](docs/M10-report.md), [reference and plan](docs/M10-plan.md)
and [reproduction](docs/M10-reproduction.md). Physical ARM64 stays pending.'''
new='''M10's bounded QEMU desktop prototype is complete, including authenticated lock,
notifications, input/accessibility/scaling and signed-slot integration. See
[M10 closure](docs/M10-closure.md) and [M10 report](docs/M10-report.md) for the
qualified scope. Physical ARM64 remains pending.'''
assert old in s;s=s.replace(old,new)
s+='''\n\n## M12 encrypted installation prototype\n\nLinux 7.3.4 native-only x86-64/ARM64 QEMU qualification passed: guarded Rust\nregular-file installation, encrypted user state, recovery, PAM unlock, signed\nupdate/fallback, interruption at the unlock prompt and modified-signature denial.\nThis is not a physical installer or production OS release. Existing M11 Windows\nprofiles and the ThinkPad USB are separate and have not been upgraded by M12.\nPhysical ARM64 remains pending. See [verified report](docs/M12-results.txt) and\n[reproduction/evidence map](docs/M12-reproduction.txt).\n''';p.write_text(s)
p=Path('AGENTS.md');s=p.read_text();s+='''\n\nAccepted M12 Linux 7.3.4 QEMU profiles are build/m12-k734r2-{arm64,amd64}\nand matching build/m12-k734r2-stage-* on Macintosh HD2. See\nevidence/m12-k734r2/verified-results.json for the bounded native-only scope.\nPreserve immutable masters, all case images, header backups, installer-live\noverlays and original absolute backing paths. Header backups remain private.\nThe unaccepted build/m12-k734-* profiles failed RAUC/kernel status compatibility;\nall earlier m12/r5-r13 pilots remain unaccepted and retained. Do not relink or\nreuse those historical paths for new bytes. The r2 ARM native-ab-control.img is\na rejected pre-boot read-only clone; corrected controls use the separate\nnative-ab-control-r2.img on both architectures. Preserve both, with the\ncontrol-readonly-pilot failure record and resumed queue provenance.\nNew writable raw test clones must explicitly use mode 0600; never change the golden.\nPhysical ARM64 and physical M12 ThinkPad installation are pending; USB unchanged.\nThis profile omits Wine/translation, uses development trust/synthetic credentials\nand fixed-command QEMU test agents, and has no Secure Boot/verified-boot claim.\nARM64 remains a 4 KiB kernel/ELF profile; the custom virtual-driver closure and\noptional no-BTF filesystem-filter limit are not general hardware/security support.\n7.4 release candidates and any future LTS designation are not adopted by this result.\n''';p.write_text(s)
Path('docs/M12-progress.txt').write_text('ZunoOS M12 — verified bounded QEMU milestone\n\n'+summary+'\nAll acceptance gates passed; artifact readback is verified. Publication readback is recorded separately.\n')
print('M12_VERIFIED_DOCUMENTATION_UPDATED')
