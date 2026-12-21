# R6 · Updatable boot integrity

**21 December 2026. Passed on x86-64 and ARM64 in QEMU with throwaway keys. Not a release.** The test systems derive from the signed 1.3.19 images. Physical hardware is untested.

## What changed

| Part | Change |
|---|---|
| `bootcheck/` | New checker. Verifies a slot's signed record and full payload before root is mounted and before the disk passphrase prompt. Uses partition names, not disk names. |
| `updates-r6/` | Disables the target slot, writes its record, installs, checks the written payload, then activates it. |
| `scripts/r6/build-root.sh` | Adds the checker to the reviewed initramfs and proves nothing else in it changed. Sets `activate-installed=false`. Corrects the "M8 experimental hardware diagnostic" and "Synthetic test credentials" identity text. |
| `scripts/r6/build_template.py` | Installs the release's own image on slot A and creates both record files. |

The installer source is unchanged. ZUNOBOOT now has 46 MiB free on x86-64 and 45 MiB on ARM64.

## Results

| Test | x86-64 | ARM64 |
|---|---|---|
| Real installer, encrypted disk, cold boot | Pass | Pass |
| 1.3.20 → 1.3.21 → 1.3.22 → 1.3.23, then rollback, file kept | Pass | Pass |
| Damage, forgery, clock, disk-full and power-cut cases | 22/22 | 22/22 |
| Update to 1.3.24 from the desktop, restart, file kept | Pass | Not run |

The third version in a row is the step R4 and R5 cannot take. The fault cases cover nine kinds of slot or record damage, both records damaged, a destroyed second slot, a candidate that fails its health check, clocks at 1970 and 2031, an update from another signer, a full disk with a retry, and a power cut at six points. Every case left one verified system with the saved file, except two damaged records, which correctly started nothing.

There are also 12 host tests for the checker, 3,000 mutated records with no memory errors, and 16 updater unit tests.

## Limits

- Test keys only. A signed R6 needs the owner's offline signatures.
- Power cuts stopped the VM. They do not model a drive losing its own cache.
- All test releases use the same kernel, so a changed kernel version was not exercised.
- Rescue media does not yet rebuild a damaged record.
- Installations from the public 1.3.16 release cannot update to R6. The missing record makes the new slot refuse to start and the old one returns. They need a fresh installation.
- Someone who can rewrite the disk can still replace GRUB. That is CORE-12.
- Android, Windows and native app workflows were not repeated.

## Found while using the desktop

The update screen keeps saying "The updater is checking the selected bundle" after the update has finished. The user must press **Check progress**. The System page also still says "ZunoOS development preview".

## Reproduce

`tests/r6/` holds the lab. Set `ZUNO_LAB` to a working folder. Evidence is in `evidence/r6-boot-records-r1/`.
