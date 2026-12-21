#!/usr/bin/env python3
import json
from pathlib import Path
E=Path('evidence/m10-release');r=json.loads((E/'verified-results.json').read_text());assert 'milestone complete' in r['status']
p=Path('docs/M10-closure.md');s=p.read_text();assert 'Status: qualification in progress.' in s;s=s.replace('# M10.9–M10.10 closure qualification','# ZunoOS — M10 Complete: Verified Desktop Prototype Results\n\n15 November 2026')
s=s.replace('Status: qualification in progress. This file is not a completion certificate.','Status: M10.9 and M10.10 verified on x86-64 and ARM64 in QEMU. The full M10\ndesktop prototype milestone is complete within the scope and limits below.\nThis is not a production OS release or physical hardware certification.')
s=s.replace('Both successful and corrupt-candidate BIOS scenarios must\nverify that the EFI probe and failed mount are absent.','All three final BIOS scenarios verified that the unwanted EFI probe and failed\nmount were absent.')
s=s.replace('its signed cases must pass before acceptance.','its final signed cases passed before acceptance.')
s+='''
## Accepted artifacts and proof locations

Canonical read-only desktop masters on Macintosh HD2:
- /Volumes/Macintosh HD2/ZunoOS/build/m10.10-release-arm64/rootfs.ext4
- /Volumes/Macintosh HD2/ZunoOS/build/m10.10-release-amd64/zunoos-m8-thinkpad-bios.img

ARM64 also uses its sibling vmlinuz, initrd.img and evidence.vfat. These are QEMU
qualification profiles, not an instruction to overwrite the ThinkPad USB.
Signed native-only integration profiles are build/m10-ab2-arm64 and
build/m10-ab4-amd64. The latter reuses AB3's exact signed OS payloads and adds the
BIOS explicit-mount boot configuration. Earlier AB2/AB3 x86 images and precondition
failures remain preserved as separate pilots. All prior accepted M10.1–M10.8
masters/backing chains and the user's restored desktop-preview image are retained.

Machine-readable completion: evidence/m10-release/verified-results.json.
Fresh full-file image/binary/bundle readback: evidence/m10-release/final-artifacts.json.
Each stopped-disk audit and full virtual-byte comparison has an individual JSON
and log. Final signed results: evidence/m10-ab2/final-matrix-guest-results.json and
six per-scenario independent *-audit.json files. Display render results and
stopped-disk audits use *-display-render-* names. Final manual visual review is
recorded in evidence/m10-release/visual-review.json. Rejected early captures,
load/timeouts and developer orchestration failures are retained, not counted as
accepted runs. The accepted x86 current-slot scenario exercised actual timed-out
confirmation calls followed by successful retry and the full remaining desktop
workflow. The ARM64 accessibility model also passed ASAN/UBSAN; leak detection
was disabled, so this is not a complete leak audit.

Every final artifact has a SHA-256 value; public package/registry/module/boot
provenance is copied into evidence/m10-release/artifact-provenance. Bulk images,
test overlays and source package live on HD2. Source, reports and small evidence
remain in the existing local repository; the retained active compiler VM uses
the configured internal-SSD exception. Private development signing keys remain
internal and are excluded from the source/evidence archive.

## What is complete and what remains pending

M10.1–M10.8 historical increments are retained and their 350 native regressions
are included in the final 401-assertion suite. M10.9 adds real bounded application
notifications. M10.10 closes the declared session-lock, compose input, display,
native accessibility and signed-desktop integration gates on both QEMU targets.
The completion statement applies to this desktop prototype scope only.

Physical ARM64 remains pending. New M10 features are not physically qualified;
the ThinkPad USB is unchanged. Mobile layouts, full multilingual IMEs/fonts,
full assistive-technology coverage, production account/boot/disk security,
production hardware/installer/recovery qualification and broader compatibility
remain future gates. Earlier Windows-app results and memory limits remain in
M7; neither fresh Windows-app execution nor ARM64 Windows translation nor macOS
application support is claimed here. Historical M9 power-cut/negative tests are
not presented as rerun M10 cases. Controlled physical boot-speed benchmarks and
arbitrary-storage-stall availability remain unqualified.
''';p.write_text(s)
p=Path('docs/M10-report.md');s=p.read_text().replace('Latest accepted increment: **M10.8, persistent Trash recovery**. Its verified results and limits are recorded below.','Latest acceptance: **M10.9 and M10.10 complete the M10 desktop prototype in x86-64 and ARM64 QEMU**. See [M10 closure results](M10-closure.md) and `evidence/m10-release/verified-results.json`. Physical ARM64 remains pending; the ThinkPad USB is unchanged. The entries below retain historical increment results and their then-current status.');p.write_text(s)
p=Path('docs/M10-plan.md');s=p.read_text();s=s.replace('# M10 desktop workflow increments','# M10 desktop workflow increments\n\nCurrent status: all ten desktop prototype increments are verified within the\ndocumented x86-64/ARM64 QEMU scope. See M10-closure.md and\nevidence/m10-release/verified-results.json. Physical ARM64 remains pending;\nhistorical open-status text below records the plan at each earlier increment.',1);p.write_text(s)
p=Path('README.md');s=p.read_text();needle='This is **not a desktop OS release**.';s=s.replace(needle,'M10.1–M10.10 now verify the native desktop prototype, bounded notifications, session locking, compose/scaling, native accessibility and six signed integration scenarios on both QEMU targets. Physical ARM64 and production release qualification remain pending. '+needle,1);p.write_text(s)
p=Path('docs/milestones.md');p.write_text(p.read_text()+'''

M10.9–M10.10 (15 November 2026): full M10 desktop prototype scope verified on
x86-64 and ARM64 QEMU. Bounded freedesktop notifications, compositor session
lock/PAM helper, Latin compose, qualified logical/display scaling, native AT-SPI
and standard discovery pass, with 401 native assertions plus deadline/auth/
protocol/accessibility/runtime checks per architecture. Three normal and two
security boots per target, display scans, independent state audits and six
signed upgrade/rollback scenarios passed. Fixed virtual inbox initialization,
BIOS unwanted automount and bounded update-confirmation retries. Resource gates
pass; full artifact readback and source/evidence package recorded. Canonical
masters: HD2 build/m10.10-release-{arm64,amd64}. Signed native-only fixtures:
build/m10-ab2-arm64 and build/m10-ab4-amd64. M10 closes as a QEMU desktop
prototype, not a production release. Physical ARM64 remains pending; ThinkPad
USB unchanged. See M10-closure.md and evidence/m10-release/verified-results.json.
''')
p=Path('AGENTS.md');p.write_text(p.read_text()+'''

Accepted M10.9/M10.10 canonical masters are build/m10.10-release-{arm64,amd64};
see evidence/m10-release/verified-results.json and docs/M10-closure.md for the
bounded full-M10 QEMU closure. Preserve read-only masters, all workflow/security/
display/standard-discovery overlays, audit clones/export deltas and original
backing paths. Rejected startup/render/auth-load and orchestration pilots remain
preserved; do not count them as accepted tests or delete them by name.
Signed accepted native-only fixtures are build/m10-ab2-arm64 and
build/m10-ab4-amd64 (AB3 payloads plus explicit BIOS mounts). Preserve all earlier
AB/AB2/AB3 images, precondition failures, module provenance and their logs.
Current signed fixtures are QEMU-only curated-driver profiles, exclude optional
Wine, use development trust and synthetic session credentials, and are not USB
or production recovery releases. Canonical x86 desktop retains existing Wine;
no fresh Windows-app qualification is implied. Physical ARM64 remains pending;
ThinkPad USB unchanged; ARM64 remains the verified 4 KiB kernel/ELF profile.
The configured compiler-only loop queue tuning is restored before shutdown;
never treat that developer setting as a target OS or physical disk change.
''')
print('M110_DOCUMENTATION_FINALIZED')
