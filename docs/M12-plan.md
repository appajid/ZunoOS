# M12 installer and encrypted-state QEMU qualification

Scope fixed before implementation: guarded native Rust offline installation to
new regular-file virtual disks only, native-only desktop, x86-64 BIOS and ARM64
EFI, encrypted writable state, real firmware boot, recovery-key boot and signed
A/B update preservation. Start from retained M10.10 native A/B integration and
M11 native C++/Rust components. No optional Wine or translator by default.
Physical ARM64 remains pending. No physical disk, ThinkPad USB, dual boot,
resizing existing installations or production deployment is authorized here.
Reference-device installation is a later gate, not implied by QEMU completion.

Installer must validate architecture, root-owned package identity, fixed layout,
new target path, capacity, exclusive target creation and explicit destructive
intent before creating anything. No block-device targets or symlinks accepted.
No in-place encryption migration. Refuse existing destinations. Incomplete
installation never receives the final completion marker. No automatic cleanup
of partial evidence. Per-install disk/partition/filesystem/LUKS identities and
machine-id must be unique; inherited machine/session credentials must not ship.
User password and recovery material enter through protected file descriptors,
never command arguments, image keys or logs. Root login locked. Header recovery
backup stays outside the installed disk; test credentials are synthetic.

Encryption: LUKS2 AES-XTS-plain64 512-bit key with Argon2id bounded to 64 MiB,
two threads and calibrated ~1 second key derivation. Bound is a low-memory
prototype compromise; record actual header parameters. Independent user and
random recovery keyslots. User documents/app state/identity/shadow in encrypted
state; system slots/bootloader remain unencrypted and do not gain integrity
protection against an evil-maid attack. No Secure Boot/authenticated boot or
swap/hibernation encryption claim. No swap enabled. No keys embedded in initrd.
Recovery must be tested, not inferred from successful luksAddKey.

Acceptance: component tests on both target ABIs; invalid/cancelled/existing/
symlink/wrong-source/undersized install refusals without overwriting bytes;
install two unique identities per target; boot actual installed BIOS/EFI disk;
wrong key denied, user and recovery key boots; wrong recovery key denied;
header backup restoration on a disposable clone; exact private file persistence
through signed update and failed-candidate rollback with both encrypted state
and GRUB selection independently audited. Confirm locked ciphertext cannot be
mounted as ext4. Preserve slots, private modes and native desktop health.
Observe memory, idle CPU and boot/unlock timings; no physical speed claims.
Budgets: own new Rust helper <=512 KiB, C++ desktop growth zero vs M11, no new
idle installer daemon, desktop idle growth <=32 MiB against comparable native
A/B baseline and <=3% CPU, installed template <=3 GiB virtual, incremental
crypto/provisioning packages <=32 MiB. Any failed gate stays open explicitly.

Use HD2 for templates, installed disks, caches, archives and retained overlays.
Compiler uses existing SSD exception. Run guest tests sequentially and retain
complete logs, independent stopped-disk audits, source hashes and readback.
No changes to historical masters or absolute backing chains. Publish detailed
support limits and verified results only after checks complete.

Sampling clarification before boot qualification: after 60 seconds settling from
health readiness, take three M12 CHECK snapshots on the same idle boot, each
with two quiet 30-second /proc/stat windows. Compare the three-sample median
RAM against a fresh native M10 A/B control using the same QEMU configuration.
Record fixture/process differences; budgets remain unchanged.
