## Managed Alpha for QEMU testers

Use a disposable, offline virtual machine and test data only. The installer has a local administrative console. Keep the console private. Do not flash a USB drive or install on physical hardware.

1. Start with the [QEMU test guide](https://github.com/appajid/ZunoOS/releases/download/v1.3.16-managed-alpha.1/ZunoOS-1.3.16-QEMU-Test-Guide.md) and [SHA256SUMS](https://github.com/appajid/ZunoOS/releases/download/v1.3.16-managed-alpha.1/SHA256SUMS).
2. Choose **x86-64** for q35 with BIOS or **arm64** for virt with UEFI. Download both the matching `.img.zst` and `.raucb` assets. GitHub’s automatic source archives contain documentation only.
3. Verify the files. The base installer provisions **1.3.10 on slot A**. Use the desktop update picker to apply the signed **1.3.16 update to slot B**. Restart and check the version and slot with F12.

SHA-256 of `SHA256SUMS` is `312e0601b9cdd7f8f7d3eda108f2d87a42643005ade6870a16bf82bf3c00c673`. The installer template and updates have signature checks. This test release has no separately signed 1.3.16 release index.

## What we tested

On both QEMU architectures we booted the base installer and verified its signed template. We tested the first update using a saved clean installation from that template. We did not repeat blank-disk provisioning in this run.

In a separate lab test, Android Notepad reopened its original saved note after the signed 1.3.15 A to 1.3.16 B update and after operator-selected rollback to A. We checked the reading pane and the saved database records. Optional Android and Windows runtimes and third-party apps are separate from these downloads.

## Known limits

An earlier x86-64 kernel panic remains under investigation. Android cold launch can take several minutes in emulation. With the installer mounted read-only, the boot filesystem check can warn that it lacks write access. Keep the installer read-only. Stop if the signed template check fails. Physical ARM64 testing remains pending.

Please [report issues](https://github.com/appajid/ZunoOS/issues) with the architecture, QEMU version, acceleration, slot, steps and symptoms. Keep disk images, credentials, recovery material and private logs off GitHub.
