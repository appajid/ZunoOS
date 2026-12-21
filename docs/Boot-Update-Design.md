# CORE-06 · Updatable boot integrity

**Status: implemented and tested in QEMU with throwaway keys, 21 December 2026.** See [results](R6-Boot-Records-Results.md). It does not change R4 or R5 and does not approve a release.

## Problem

The R4/R5 boot guard (`config/installer/verify-squashfs-root`) has one SHA-256 for A and one for B built into an initramfs on ZUNOBOOT. GRUB loads that initramfs, and one kernel, for both slots.

RAUC writes only the two root partitions, and `trust/main.cpp` accepts only a `rootfs` image. Nothing in an update changes ZUNOBOOT. So:

1. Any system image other than the exact 1.3.10 A and 1.3.19 B pair is refused at boot. The new slot falls back.
2. A kernel or initramfs fix cannot be delivered by an update.
3. One damaged kernel or initramfs file on ZUNOBOOT stops both slots.

The R3 and R4 reviews already say new payloads need matching authenticated metadata. This is a design for it.

## Proposal

**Give each slot its own signed record, and return the kernel and initramfs to the slot.**

| Item | R4/R5 | Proposed |
|---|---|---|
| Kernel and initramfs | One shared copy on ZUNOBOOT | Inside each root image, as in `config/updates/grub.cfg` |
| Expected hash | Fixed in the shared initramfs | Per-slot record on ZUNOBOOT |
| Who writes it | Installer build only | Installer for A, updater for the inactive slot |
| Authentication at boot | None | Existing update signature, checked against pinned certificates |
| Bundle format | rootfs only | Unchanged |

### The record is the signature you already make

Each signed bundle ends with a CMS block containing its manifest: compatible name, version, root size and root SHA-256. `zuno-trust` already extracts and checks it. The updater saves that same block as the slot's record. No extra signature is needed for an update.

Use two preallocated files, `slots/A.rec` and `slots/B.rec`. Each holds a magic value, a length, the CMS and a SHA-256 of the contents. Rewrite the inactive file in place, then sync. ZUNOBOOT is ext2 with no journal, so avoid creating or renaming files there during an update. The active slot's file is never opened for writing.

### Boot check

A small `zuno-bootcheck`, built from the verifier code in `trust/main.cpp`, replaces the shell guard in each slot's initramfs. Before mounting root it must:

1. Accept exactly one `rauc.slot` value and its matching partition.
2. Read that slot's record with strict size limits.
3. Verify the CMS against the one pinned leaf certificate.
4. Require the exact architecture and update role.
5. Hash exactly the signed number of bytes and compare.

A failure reboots with the trial flag still used, so GRUB tries the other slot, as today.

**Do not check certificate expiry or CRL freshness at boot.** Those checks stay at install time. At boot, an old certificate or a flat clock battery would otherwise make a healthy machine unbootable. A throwaway-key OpenSSL test on 21 December confirmed this: normal checking refused a valid record with the clock 400 days ahead or at 1970. With time checking off, the valid record passed, and altered and truncated records were refused.

### Update order

| Step | Action | If power is lost here |
|---:|---|---|
| 1 | Verify the staged bundle | Current slot boots |
| 2 | Mark the inactive slot bad, sync, read back | Current slot boots |
| 3 | Rewrite the inactive record, sync, read back | Current slot boots |
| 4 | RAUC writes the inactive root | Current slot boots |
| 5 | Hash the written root against the record | Must be tested: RAUC may already have activated it |
| 6 | RAUC activates the slot, receipt becomes ready | New slot boots, or the current slot |

RAUC normally activates at the end of step 4. Either stop it doing so and activate explicitly after step 5, or keep its behavior and let the boot check catch a bad write. **Prefer explicit activation.** Existing interruption evidence (`docs/A3.2-abcut-results.txt`) shows `B_OK=0` during a partial write on both architectures. Step 2 makes that state explicit before the record changes.

### Fresh installation

Slot A needs a record too. The simplest option is to install the release's own root image on A, so its record comes from the release bundle. That also removes the old 1.3.10 base from new installers. Upgrade tests then need a separate, older signed starting image.

Signing order becomes: update manifests, then installer template pins (the template contains A's record), then release index. These depend on each other, so they cannot be signed in one batch.

### Key changes

Each slot's initramfs carries the certificates that signed that slot. The build must refuse an image whose embedded enrollment differs from its signer. After a key change, the old slot still boots with its old certificates.

## Limits

- This detects damage, mixed-up slots and incomplete writes. Someone who can rewrite the disk can still replace GRUB, or the initramfs inside a slot. That needs Secure Boot (CORE-12).
- GRUB loads the slot's kernel before the check runs. A damaged kernel that hangs needs a manual restart, after which the used trial flag selects the other slot.
- An older, validly signed image still passes at boot. Downgrade policy belongs at install time.
- The check happens once per boot. dm-verity would check every read and avoid the full scan. The record has a version field so this can follow later.
- `/dev/vda` names remain. Physical hardware needs partition UUIDs and its own qualified updater policy (CORE-02).

## Effect on existing releases

- **R4 and R5 installations** cannot use this without changing ZUNOBOOT. Treat them as disposable and reinstall.
- **R5 signing** would authenticate media that cannot take the next version. Recommended: do not sign it. Owner decision.
- **R6 enrollment** creates keys only and does not depend on this design. It can go ahead separately. R6 media should wait.

## Work and acceptance

1. **Check two assumptions.** Confirm libcrypto is already in the slot initramfs through cryptsetup, and measure the size change. Confirm how the pinned RAUC version can defer activation.
2. **Build `zuno-bootcheck`** with host tests for every refusal below.
3. **Change the updater** to write the record and activate explicitly. Keep the 64 MiB limit.
4. **Change the builder and installer** to create both record files and A's record. Restore the per-slot GRUB paths.
5. **Test on both QEMU architectures** using disposable keys.

Required results, per architecture:

- [ ] Fresh A boots. Update to B, then B to a **third** version on A, then to a **fourth** on B. This is the test R4 and R5 cannot pass.
- [ ] The update delivers a different kernel, and rollback boots the previous kernel.
- [ ] Refused with fallback: flipped root bit, altered record, truncated record, empty record, A's record in B, wrong architecture, wrong signer.
- [ ] Both records damaged: no boot, and rescue can restore them.
- [ ] Power cut in every step of the table. The machine always boots one verified slot and saved files are intact.
- [ ] Boots with the clock at 1970 and after certificate expiry. An update is refused in both cases.
- [ ] Low space and a full ZUNOBOOT leave the active slot unchanged.
- [ ] Boot time and updater memory compared with R4.

## Decisions

The owner delegated the approach on 21 December 2026. R5 will not be signed and this work goes into R6. New installations start on the current release.
