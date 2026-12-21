# M13 reliability and budgets — scope before implementation

M13 follows the approved roadmap's reliability, soak, suspend, memory-pressure
and regression milestone. This increment qualifies the M12 Linux 7.3.4 native
QEMU profile; physical ARM64 and physical M13 ThinkPad tests remain pending.
No USB write, hardware certification, Windows-layer requalification or production
release is implied. Existing goldens and all original backing paths are retained.

Use fresh regular-file copies on Macintosh HD2, explicitly mode 0600. Keep the
native SquashFS roots, kernel and C++/Rust runtime bytes identical to M12 unless
a demonstrated defect requires a separately versioned fix. Test-only initramfs
injection binds a fixed-command observer over the existing QEMU observer from
a read-only tools share. A small dependency-free Rust pressure/IPC probe runs
only for tests; no production package, background service or indexer is added.
Never edit a shell recipe while it is executing.

Per architecture:
- Three firmware boots of the same encrypted disk; validate identity, native
  desktop health, new-password PAM unlock and private file/Trash persistence.
- At least 30 minutes elapsed soak in the first boot, with seven quiet samples
  and CPU windows, repeated native GUI and IPC workflows, and no spontaneous
  session loss, panic, global OOM or unexpected service failure.
- A 600 MiB resident allocation within a 704 MiB cgroup while native GUI saves
  a document and responds; verify real allocation and available memory <=30%.
- A separate 96 MiB cgroup deliberately exceeds its limit. Require oom-kill
  attribution to the probe, unchanged desktop PIDs and successful subsequent
  GUI/IPC. This is not a claim that the whole OS runs in 96 MiB.
- Three controls-broker crash/socket-activation recoveries and three Settings
  child-app crash/reopen checks; do not claim whole-compositor crash recovery.
- Three genuine virtual suspend/wake cycles if the board advertises a supported
  QMP wake contract and guest suspend state. Lock before sleep; verify retained
  lock, keyboard/pointer, Settings and files after wake. Do not substitute a
  VM pause/freezer diagnostic for suspend. Unsupported virtual ARM suspend stays
  explicitly unqualified and remains a physical release gate.
- Independent stopped-disk filesystem, user-data/modes/ownership, identity,
  root-slot SHA and boot-state audits after the three boots.

Budgets fixed before tests: 1 GiB/two vCPUs/1024x768, no guest NIC; settled RAM
<=M12 median+32 MiB, quiet CPU <=3%, late-vs-initial settled RAM growth <=16 MiB,
launcher RSS growth <=8 MiB and FD growth <=4. Native root payload and desktop
binary growth zero; test probe <=512 KiB and excluded from production roots.
ARM64 retains its 4 KiB kernel/ELF profile. ARM uses HVF and x64 TCG on this Mac;
measurements are guest observations on external HD2, not physical speed claims.

Acceptance requires actual runtime logs, screenshots, cgroup/OOM attribution,
capability-specific suspend results, independent disk audits, original-reference
comparisons, complete artifact readback and clean compiler shutdown. Rejected
attempts stay preserved. Report security-maintenance ownership and unresolved
release gates; no calendar commitment or M14 production acceptance follows.

A demonstrated x86 virtual-suspend defect required a separately versioned driver
fix: R7 preloads the signed native-2D module override from its new QA initrd, with
exact runtime build-ID verification. vmlinuz/native roots stay identical; the
effective module changes. R7 ARM64 and the corrected R9 x86 diagnostics profile must repeat full tests;
R3 results do
not substitute for them. See M13-driver-fix.txt for retained failures and limits.

The earlier candidates were ARM64 R14 and x86 R16; both are superseded by R20. Targeted diagnostics required
a QEMU-only LPC PM/SCI restore quirk and a native resume policy that does not
assume USB evidence directories. Both effective policies are tested; x86 also
requires a three-cycle focused power-register/clean-shutdown preflight before
its fresh full soak. See M13-driver-fix.txt and final acceptance, not older names.

R17/R20 budget follow-up (original guards retained)
R16 x86 failed RAM growth (17.625 MiB >16). R17 introduced a 4 MiB volatile
journal policy, but x86 still failed the absolute late-median ceiling (266.578125
MiB >265.65625). ARM R17 passed its full soak/three boots/read-only audits.
Separate R18/R19 diagnostics captured per-CPU allocator-cache variation. R20
bounds that cache with vm.percpu_pagelist_high_fraction=256 before PID 1, keeps
the journal cap, adds live verification/zone counters and reruns both complete
suites. No budget or MemAvailable calculation changed. Current R20 candidates
are not accepted unless evidence/m13-final/verified-results.json passes all gates.
