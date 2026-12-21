# Requested Linux 7.3.4 upgrade

User requested 7.3.4 instead of the current 6.12.107 Debian kernel during M12.
Kernel.org lists 7.3.4 as stable (10 November 2026); 7.4-rc2 is a testing release
and 7.4 is not yet officially listed as longterm. Keep 7.3.4 as the target and
track 7.4 without assuming its release date, LTS status or benchmark benefits.

Source: official kernel.org tar.xz and detached signature. Signature verified
against primary fingerprint 647F28654894E3BD457199BE38DBBDC86092693E, independently
published on kernel.org; complete key obtained by fingerprint from Ubuntu's
public keyserver. This is a TLS/fingerprint bootstrap, not a claimed independent
OpenPGP web of trust. Preserve original compressed source, signature and hashes
on HD2. Do not build an unverified archive.

Build native ARM64 and cross-compiled x86-64 with retained LLVM 19 toolchain,
using the existing Debian configuration as the starting point and a documented
QEMU module closure. Preserve 4 KiB ARM pages, required cgroups/namespaces,
virtio graphics/input/storage/console/RNG, ext4, SquashFS/gzip, dm-crypt/verity,
FAT and NLS, firmware boot and signature/update interfaces. Disable source-tree
Debian certificate paths; use an isolated development module-signing identity
if configured. Keep private signing keys inside the compiler/private storage.
No kernel-source Rust option is required merely to run our Rust userland.
Record config differences and actual tool versions; no hidden CPU/cache limits.

Compiler working source/build trees use its existing internal SSD exception;
archive inputs, final kernels/modules/images and evidence live on Macintosh HD2.
No change to accepted 6.12 masters, USB or physical Windows disks. No physical
ARM64 or new ThinkPad-kernel certification is implied by QEMU.

Before promotion rerun installed BIOS/EFI boot, both credential paths and denied
keys, header recovery, new login/PAM lock, signed update/fallback, persistent user
state, independent stopped-disk slot/GPT/identity audits and memory/CPU budgets
on both architectures. The original M12 6.12 installer baseline has two successful
ARM64 installs but encrypted boot is unaccepted: init-bottom ORDER stopped udev
before the custom unlock script. Move unlock ahead of udev cleanup, and pause
boot-trial consumption during the human unlock prompt, rearming it once the key
is accepted. Validate interruption during unlock as well as wrong-key shutdown.
These fixes must be carried into the new kernel candidate, not hidden as passes.

7.3 stable maintenance is our responsibility once replacing Debian's kernel.
The official release status does not establish ZunoOS-specific speedups.
