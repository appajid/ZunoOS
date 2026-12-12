# ZunoOS

**Managed Alpha · QEMU test builds**

ZunoOS is a lightweight desktop OS built on a minimal Debian base. This repository hosts tester instructions and release downloads for virtual machines.

[View test releases](https://github.com/appajid/ZunoOS/releases)

## Choose your guest

| Guest | Boot profile | Installer |
| --- | --- | --- |
| x86-64 | QEMU q35 with BIOS | x86-64 |
| ARM64 | QEMU virt with UEFI | arm64 |

Use an isolated VM and a new, disposable virtual disk. Keep networking disabled. Physical ARM64 testing is pending. Do not write these images to a USB drive or install them on a physical disk.

## What to download

Choose the installer and update from the **same release and guest architecture**. The installer provisions a base system. The signed update brings the installed desktop to the release version. Follow the release instructions and check the published hashes before booting. GitHub's automatic source archives contain this repository's documentation only.

The Android runtime and third-party apps are separate from the base installer. An earlier x86-64 test encountered a kernel panic. The cause is still under investigation. Use test data only.

## Report a problem

Include the release tag, guest architecture, QEMU version, acceleration mode, RAM, CPU count and steps to reproduce. Describe what you expected and what happened. Redact personal data. Never attach disk images, recovery headers, credentials, private keys or unredacted diagnostics.
