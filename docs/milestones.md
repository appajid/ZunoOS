# ZunoOS milestone status

Status baseline: 13 November 2026. No milestone is accepted solely because a
script or document has been written. Codex owns design, implementation,
verification, testing, bug fixes and regression checks.

| Milestone | State | Evidence or remaining gate |
|---|---|---|
| M0 Build contract | Accepted for console prototype | Locked inputs, working Linux builder, both architecture plans, clean checkout tests and recorded limitations; see M0-M1 report |
| M1 Minimal boot | Accepted in QEMU | Two fresh rootfs builds and passing console boot checks per architecture; hashes, package inventories and serial logs saved |
| M2 Baseline report | Accepted for final QEMU console images | Six measured boots, eighteen stable RAM snapshots, positive filesystem checks, no boot warnings/errors; report and raw evidence verified |
| M3 Graphics session | Accepted for QEMU graphics preview | Six measured dual-architecture boots, visible input changes, stable idle/warm RAM, three logout modes and two forced failure cleanups; final image and evidence audits pass |
| M4 Native app and IPC | Accepted for QEMU native app prototype | Six measured boots, typed IPC and denial checks, responsive pause/crash recovery, three logout modes on each target, image and evidence audits pass |
| M5 Application contract | Accepted for QEMU application contract prototype | Six measured boots, manifest/integrity and authorization checks, picker grants/denials/cancel, state restore and pending revocation, repeated cleanup and independent image/evidence audits pass |
| M6 Shell increment | Accepted for QEMU desktop shell prototype | Six measured boots, ordinary and warm-up workflows, pointer controls on both targets, resource/permission checks, minimum-size resize, read-only image and independent evidence audits pass |

| M7 Windows proof | Functional proof verified in x86-64 QEMU with PSS limitation | Three fresh-prefix vendor install/GUI save/reopen/uninstall workflows, independent ZIP and image audits, native desktop regression and profile cleanup pass; 128 MiB aggregate Wine PSS target remains unmet |

| M8 Physical hardware | Awaiting identified devices and access | ThinkPad Edge E530 3259T2Q x64/Legacy BIOS/8 GiB candidate reported; controller inventory, USB capacity and access pending; no physical x86-64 or ARM64 ZunoOS boot, peripheral, audio or suspend result verified; see M8-readiness.md |

The remaining M9–M15 milestones are defined in the approved architecture
document. No desktop release date is committed. Hardware-specific checks stay
unverified until actually run on identified hardware.

Acceptance is limited to the documented virtual-device profiles. M2 validates a
settled console baseline and M3 validates one native Wayland surface and session
lifecycle. M4 validates a C++ app and Rust service with typed IPC and restart
recovery; see `M4-report.md` and `M4-design.md`. M5 validates a single
manifest-driven application lifecycle and curated read-only file grants; see
`M5-report.md` and `M5-design.md`. A complete desktop, physical-device performance,
Windows applications
and mobile behavior remain unverified. See `M3-report.md` and `M3-design.md` for
the current graphics scope; historical build limits remain in `M0-M1-report.md`.

M6 validates a native launcher, Settings entry and window controls on one virtual
output. See `M6-report.md` and `M6-design.md` for accepted scope and the historical
M3 resource comparison. It remains a prototype with a trusted desktop/broker.
