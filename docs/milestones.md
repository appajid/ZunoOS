# ZunoOS milestone status

Status baseline: 12 November 2026. No milestone is accepted solely because a
script or document has been written. Codex owns design, implementation,
verification, testing, bug fixes and regression checks.

| Milestone | State | Evidence or remaining gate |
|---|---|---|
| M0 Build contract | Accepted for console prototype | Locked inputs, working Linux builder, both architecture plans, clean checkout tests and recorded limitations; see M0-M1 report |
| M1 Minimal boot | Accepted in QEMU | Two fresh rootfs builds and passing console boot checks per architecture; hashes, package inventories and serial logs saved |
| M2 Baseline report | Accepted for final QEMU console images | Six measured boots, eighteen stable RAM snapshots, positive filesystem checks, no boot warnings/errors; report and raw evidence verified |
| M3 Graphics session | In verification | Native C++ Wayland surface, input, bounded redraws and logout; fresh images and repeated dual-architecture checks pending |
| M4 Native app and IPC | Proposed | C++ client and Rust service, positive and negative checks |

The remaining M5–M15 milestones are defined in the approved architecture
document. No desktop release date is committed. Hardware-specific checks stay
unverified until actually run on identified hardware.

Acceptance is limited to the documented console prototype. M2 validates a
settled console baseline; desktop and physical-device performance remain unverified. See
`M0-M1-report.md` for reproducibility limits and resolved failures.
