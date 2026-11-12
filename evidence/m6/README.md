# M6 accepted verification cohort

Production input commit: 880ffbf (full hash in source-commit.txt).
Both targets use QEMU TCG, two vCPUs, 1 GiB RAM, 1024 by 768 and no NIC.
The builder was powered down before the fresh sequential suite.

Six measured boots alternate x86-64 and ARM64, with three RAM phases per boot
and three samples per phase. ordinary/ contains two collector-free workflows;
warmup/ contains two excluded full warm-ups. window-buttons/ contains two extra
ordinary boots with pointer maximize, restore, minimize and close controls.
These preparation and pointer boots are excluded from resource medians.

The independent audit re-parses raw logs, re-derives scanout geometry, validates
source/image/log/pixel hashes, and rejects tampered RAM data and a corrupt PNG.
Settings is resized to exactly 640 by 600 after a below-minimum drag.
Post-suite checksum logs confirm unchanged golden images. Package inventories
match M5 exactly. Source manifests include analysis tooling at build time;
source-verify.log checks the 55 selected production inputs against this tree.
The executed workflow harness is also retained and hashed in every record.

Earlier pilots, the rejected helper-startup attempt, the functionally passing
but visually rejected pre-layout cohort and the failing minimum-size preflight
are kept separately. None supplies final medians. See m6-development/README.md.
Results establish the documented QEMU prototype scope, not physical hardware,
Windows applications, mobile behavior or a complete desktop.
