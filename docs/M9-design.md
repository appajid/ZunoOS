# M9 signed A B update and recovery prototype

The approved roadmap places update recovery before the next desktop feature
milestone. M9 is limited to disposable QEMU test storage on x86-64 and ARM64.
The physical ThinkPad USB is not an update target; physical ARM64 stays pending.

The existing native C++ desktop and Rust platform remain the health workload.
RAUC verifies signed verity bundles and writes the inactive system slot. A
small Rust controller stages local bundles, serializes requests and confirms a
boot only after a native frame, platform IPC and persistent-data/schema checks.
RAUC is stopped after each completed operation; no new permanent updater runs.

The factory disk populates slot A only; slot B starts blank and disabled.
Each installed system slot is a read-only gzip-compressed SquashFS filesystem containing its own kernel
and initramfs. GRUB consumes a candidate attempt before starting its kernel;
only successful health checks reset that attempt. A failed candidate is skipped
on restart. Separate writable state contains user/app data, installed native
apps, update metadata and a version-1 persistence token/schema. Database-changing
migrations are deliberately excluded; system rollback is not general data undo.

The test disk has a BIOS embedding partition, EFI system partition, shared
GRUB state, two system slots and separate writable state. x86-64 uses Legacy
BIOS GRUB; ARM64 uses QEMU EDK2 and removable-media EFI GRUB. It is a single-disk
QEMU profile, not a universal physical installation layout. Test bundles are
provided over a read-only local 9P share and copied into root-private staging.
No download client, automatic deployment or GUI privilege policy is claimed.

Acceptance requires real signature rejection, interrupted staging without
losing the active system, a valid update reaching the new native desktop,
failed candidate boot/health returning to a working slot, and preserved writable
state. Check both architectures and independently inspect boot environment,
slot hashes, read-only mounts and state. Measure size and idle service presence;
report all defects and limits. Do not accept a model-only state-machine test as
proof of bootloader recovery.

Development signing keys stay outside guest images in a private local build
directory. Only the test public certificate is embedded. These keys are not a
production trust root. Secure Boot, anti-rollback protection, hardware watchdogs,
power loss during boot-environment activation, both-slots-damaged recovery,
encrypted installation and broad deployment remain separate gates.

References: the approved milestone roadmap and RAUC 1.13 integration/examples:
https://rauc.readthedocs.io/en/v1.13/integration.html
https://rauc.readthedocs.io/en/v1.13/examples.html
