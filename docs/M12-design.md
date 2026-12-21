# M12 offline installation prototype

The installer is a dependency-free Rust executable in a separate offline live
fixture. It creates a new regular-file virtual disk, never a block-device target
or an existing file. A root-owned, non-writable source pin binds architecture
and whole-template SHA256. The source is opened without following symlinks and
kept open for sparse copy; the destination is created exclusively and locked.
Copy readback precedes partition changes. GPT primary/backup tables get fresh
GUIDs and CRCs, boot filesystems get fresh IDs and GRUB is reinstalled for the
verified x86 BIOS or ARM64 EFI path. This is not a physical-disk selector.

A trusted template carries six partitions: BIOS embedding, EFI, GRUB state,
read-only system A, inactive system B, and writable state. A and B retain the
signed RAUC update/health machinery. The installed profile is native-only:
M11's exact C++ desktop and Rust controls, with optional Wine absent. No new
resident installer or unlock service is added. Curated virtual-device kernel
modules remain a QEMU-only profile, with ARM64 4 KiB page/ELF alignment.

Before creating LUKS, the copied plaintext seed partition is overwritten in
full. LUKS2 receives separate user/recovery keyslots with Argon2id, 64 MiB maximum
KDF memory, two threads and a 1000 ms calibration target. Actual header values
are audit inputs; these bounds are a prototype memory/security compromise.
AES-XTS-plain64 uses a 512-bit combined XTS key. This does not provide disk-sector
authentication. Caller-provided recovery material must be strong and stored
separately; the automated qualification uses a clearly synthetic known key.

Secrets enter descriptors 3 (volume unlock), 4 (recovery) and 5 (login password).
They are not command arguments. Rust buffers are explicitly cleared on drop;
private tmpfs scratch is removed on normal exit. An encrypted identity directory
contains a fresh machine-id and a newly provisioned zuno shadow entry. Root is
locked. The immutable root contains locked placeholder credentials, rather than
an inherited test login password. A header backup is created outside the disk,
mode 0600, before the encrypted completion marker is committed. Partial targets
are retained for diagnosis and never silently labelled installed.

The per-slot initramfs prompts on the console and opens encrypted state before
PID1, binding machine-id and shadow into the read-only root. No key is embedded
in an initrd. Three wrong passwords power off without reaching the desktop;
the current GRUB trial is reset in that authentication-failure path so a wrong
password does not count as a bad OS candidate. Real system health failures still
consume their trial and exercise the existing A/B fallback.

This protects persistent user state at rest after poweroff, subject to proper
credentials and header protection. System slots, bootloader and boot environment
are unencrypted and lack a verified-boot chain. A person able to modify them may
capture a later password. Secure Boot, TPM sealing, authenticated root, hardware
trust, swap/hibernation protection, credential rotation/revocation, unattended
provisioning, dual boot and preserving an existing installation are unqualified.
Header backups must be protected: restoring an old header can restore old key
access. Recovery tests do not prove that a lost secret can be recreated.

QEMU disks use a single virtio system drive and fixed layout/device contract.
Physical reference-device installation requires a separately reviewed device
selection path, device-independent boot discovery, appropriate drivers, boot
media, backup/erase consent and physical qualification. Neither physical ARM64
nor a physical M12 ThinkPad install is claimed. All earlier USB media is unchanged.

References consulted: cryptsetup LUKS formatting/manual and upstream FAQ:
https://man7.org/linux/man-pages/man8/cryptsetup-luksFormat.8.html
https://gitlab.com/cryptsetup/cryptsetup/-/wikis/FrequentlyAskedQuestions
