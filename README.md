# NovaOS

Desktop-first platform on minimal Debian, with C++ and Rust first-party code,
x86-64 and ARM64 native targets, optional Windows compatibility, and a future
mobile device profile.

This repository begins M0 and M1. It is **not a desktop OS release**.
See `docs/milestones.md` for verified status and `evidence/` for results.

## Host tools

```sh
cargo test --locked
cargo run --locked -- doctor
cargo run --locked -- plan x86-64
cargo run --locked -- plan arm64
```

The Rust host tool has no third-party dependencies. It validates architecture
mapping, rejects unsupported targets, inventories tools, and verifies output
manifests. Native application and service code is scheduled after boot validation.

## Linux image build

The host in this session is macOS ARM64. Debian root filesystems must be created
inside a disposable Linux VM. Do not install build dependencies on the user's
host OS. The pinned development VM is recorded in `config/builder.lock`.

Inside the Debian builder, install `mmdebstrap`, `ca-certificates`, `e2fsprogs`,
`qemu-user-static` and `binfmt-support`. Confirm foreign architecture execution
before attempting amd64 on the ARM64 builder. Package inputs resolve through
the fixed Debian snapshot in `config/build.env`, with normal archive signature
and package hash verification enabled. Only the snapshot freshness expiry is
disabled, as required for a historical archive.

```sh
sh scripts/build-rootfs.sh arm64 /var/tmp/nova-arm64-run1
sh scripts/build-rootfs.sh amd64 /var/tmp/nova-amd64-run1
cargo run --locked -- verify /path/to/exported/artifacts
```

Every run requires a new output directory. Rootfs images are development fixtures
with locked root passwords and no inbound network daemon. They print boot
evidence instead of enabling passwordless login. No real disks are modified.

Kernel and initramfs are loaded directly by QEMU in M1. UEFI boot, installer,
encryption, secure boot, system update layout and recovery are later milestones.

Two clean boots and builds per architecture are required for M1 acceptance.
Archive timestamps and package versions are pinned, but filesystem UUIDs,
initramfs details and other nondeterminism remain to be measured. Do not claim
bit-for-bit reproducibility until hashes from clean builds establish it.

## Project boundaries

Production first-party code uses Rust and C++. Shell is build/test glue. Debian
and other upstream components retain their original languages and licences.
Licensing for first-party code is undecided; no third-party licence is replaced.
No release dates or general Windows/Mac compatibility guarantees are assigned.

