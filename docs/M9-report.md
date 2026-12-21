# M9 — signed updates and recovery

14 November 2026. Acceptance is limited to the twelve verified disposable-QEMU
cases listed in `evidence/m9/verified-results.json`. Physical ARM64 remains
pending. M8 is still partially verified; M9 does not close its hardware gates.
The ThinkPad USB was not rewritten, repaired or used as an M9 update target.

## Implementation

The existing C++ desktop and Rust platform run from an immutable system root.
A new dependency-free Rust controller handles bounded local staging, exclusive
update locking, boot identity checks and boot-health confirmation. RAUC 1.13
verifies signed verity bundles and installs the inactive slot; GRUB implements
the actual slot selection. RAUC's Debian D-Bus activation package is included,
but the daemon stops after each completed operation. No permanent updater is
added to the idle desktop.

The 2756 MiB GPT test disk reserves a 1 MiB BIOS embedding partition, 128 MiB
EFI partition, 64 MiB GRUB-state partition, two 1024 MiB system slots and a
512 MiB writable-state partition, plus alignment space. The factory populates
only slot A; slot B starts blank and disabled. Each installed gzip SquashFS
root contains its own kernel and initramfs. x86-64 boots Legacy BIOS GRUB;
ARM64 boots QEMU EDK2/EFI GRUB. This is a single-disk virtual-device profile.

GRUB records a consumed attempt before loading a candidate. The Rust health
check requires the mounted root to be read-only SquashFS and to match the
selected slot's actual block-device identity. It also requires a native frame,
Rust platform IPC, the persistence token and schema version 1. A failing native
shell reaches the health deadline and triggers a reboot; GRUB then selects the
previous working slot. A successful candidate is marked good. The controller
rejects overlapping slot identities, malformed slot arguments, untrusted bundle
names and symlink inputs, and limits staging to 512 MiB.

Writable user/app state and installed native apps live outside the system
slots. The tested file is a seeded native-user-owned file, not a fresh GUI file
workflow. A successful v2 changes the system-version marker while retaining
the existing native desktop binaries. The signed badboot candidate changes the
native shell to a deliberate failure. These are update-mechanism tests, not a
claim that a new application feature was delivered in v2.

## Verified test matrix

Each row ran separately on both x86-64 and ARM64: twelve accepted cases total.

| Scenario | x86-64 | ARM64 | Required evidence |
| --- | --- | --- | --- |
| Factory boot and settled idle | Pass | Pass | Native frame, Rust IPC, read-only root, good slot A; RAUC inactive after settling |
| Altered signature | Pass | Pass | Actual CMS verification failure; slot B remains entirely zero; slot A/data unchanged |
| Wrong architecture | Pass | Pass | Trusted signature accepted, then explicit architecture compatibility mismatch; no slot write |
| Signed v1 → v2 | Pass | Pass | Actual install, reboot to B:v2, desktop/IPC healthy; exact new-root hash and saved data verified |
| Broken candidate desktop | Pass | Pass | Signed install, boot B:badboot, health failure, automatic reboot to healthy A:v1; GRUB attempt consumed |
| Interrupted inactive-slot write | Pass | Pass | QEMU stopped at reported 60% copy progress, then restarted; B hash proves a nonzero incomplete write, A:v1 boots with data intact |

The independent Linux audit checks factory-root bytes, candidate hashes,
boot-environment flags, persistence token, schema and native-user file. Failed
signature and architecture cases also require a completely unchanged 1 GiB
inactive slot. Guest pass markers alone do not establish acceptance. The final
host verifier rechecks saved serial hashes, all twelve audit records, retained
factory-image hashes and signed artifact fingerprints.

Two meaningful Rust unit tests (exact boot-slot parsing and untrusted filename
rejection) pass in each Linux architecture SDK. Locked offline rebuilds produce
the same release binary hashes used inside the images. Factory filesystem
inventories show only the development public certificate, with no development
private key files. Shell/Python syntax checks pass.

## Measured footprint and startup observations

Host: Apple M2 Max development Mac. Each guest has two vCPUs, 1024 MiB configured
RAM, virtual GPU/input and no network interface. ARM64 uses HVF; x86-64 uses TCG
emulation. These timings must not be used to compare CPU architectures or to
predict physical machine performance.

| Measurement | x86-64 | ARM64 |
| --- | ---: | ---: |
| Compressed system root, including kernel/initramfs | 397.67 MiB | 400.76 MiB |
| Valid signed update bundle | 397.99 MiB | 400.53 MiB |
| New Rust controller executable | 412,088 bytes | 395,544 bytes |
| Test disk apparent capacity | 2756 MiB | 2756 MiB |
| Settled used RAM, median of three samples | 210.65 MiB | 159.95 MiB |
| First native frame after kernel start, one baseline boot | 15.693 s | 3.959 s |
| Healthy slot confirmation after kernel start | 17.363 s | 4.357 s |
| Resident RAUC updater after settling | None | None |

RAM means MemTotal minus MemAvailable, not process PSS. The fixture waits 60
seconds after healthy startup, then samples three times five seconds apart.
It still contains the test agent and development diagnostics. Firmware and
bootloader time are excluded from the kernel-monotonic startup figures. These
are one-boot observations, not a repeated boot benchmark or blanket resource
budget acceptance. Physical ThinkPad measurements remain in the M8 reports.

The M9 x86-64 recovery fixture omits the optional Wine runtime to keep this
profile smaller. Existing M7 Windows proof and its unmet aggregate Wine PSS
budget remain unchanged. Compatibility-runtime deployment with signed updates
is a separate integration gate; this fixture is not a replacement desktop
release image. Roots retain Debian package metadata and a curated QEMU driver
set; omitted hardware drivers must not be inferred to work.

## Issues found and resolved

- GRUB could not read the first zstd SquashFS payload. Switched to gzip and
  compared the actual embedded kernel using GRUB's filesystem reader.
- Packaging with nested pseudo-filesystems mounted was rejected. The builder
  now unmounts them and asserts a single root mount before creating a payload.
- Missing 9P filesystem/autofs dependencies caused emergency startup. Restored
  the dependency closure and corrected the curated module profile.
- Installing RAUC's binary alone did not provide D-Bus activation/policy.
  Added the pinned rauc-service package, retained on-demand activation and
  removed its automatic idle startup link.
- RAUC's default mount directory was on the read-only root. Moved it to
  `/run/rauc`. Added bounded diagnostic stderr and adequate health timeouts.
- Idle cleanup now checks RAUC's Operation property before stopping it, so a
  client exit does not terminate an installation that remains active.
- A disposable fixture cleanup error removed contents before unmounting.
  Corrected cleanup order, recreated the affected test copies and reran them.
- Host workspace exhaustion invalidated two runs. Removed derived build caches,
  serialized write-heavy tests, added a free-space guard and QEMU I/O-error
  checks, and discarded each test disk only after its independent audit passed.
  Rejected logs remain excluded from the accepted matrix.

## Scope limits and next stage

This is an A/B recovery prototype on disposable test storage. It is not a
production updater, installer, secure boot chain or physical USB deployment.
Development signing keys are not production trust. Bundles use verity during
installation; the booted root does not implement authenticated dm-verity or
Secure Boot. Anti-rollback, key rotation/revocation, encrypted installation,
network delivery and GUI update authorization remain unimplemented.

The injected interruption covers inactive-slot writing, not power loss during
GRUB-environment activation or every physical storage/cache failure window.
The failed boot is a userspace desktop startup failure; kernel hangs, watchdog
resets and an unreadable kernel/initrd were not injected. Both slots corrupted
requires separate recovery media. Persistent data uses a fixed schema; general
data migrations and rollback compatibility were not tested. An interruption
can leave the private staged bundle on writable state until the next stage
operation removes it; automatic stale-cache reclamation is a follow-up.

Physical ARM64 stays pending because no device is available; future software
increments continue to require ARM64 QEMU checks. Ethernet remains untested
without a cable. The earlier USB detection miss was reported only once across
all ThinkPad tests; monitor for recurrence rather than label it a recurring
failure. Completed physical tests need not be repeated merely to proceed.

The next roadmap milestone is M10, desktop workflows: files, settings, lock
and notifications, then document workflows, input methods, scaling and
keyboard/accessibility paths in small increments. Define acceptance checks
before implementation; retain this dual-architecture update
and recovery suite as a regression gate. No calendar release commitment or
full desktop/hardware acceptance is implied.

Reproduction: `M9-reproduction.md`. Architecture: `M9-design.md`. Primary upstream
integration references: https://rauc.readthedocs.io/en/v1.13/integration.html and
https://rauc.readthedocs.io/en/v1.13/examples.html. Local verification evidence
is authoritative for the pass claims above.
