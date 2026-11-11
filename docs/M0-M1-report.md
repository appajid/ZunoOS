# NovaOS M0 and M1 verification report

## Result

The build-contract and minimal-console milestones pass on QEMU for both
x86-64 and ARM64. Each architecture has two independently constructed root
filesystems and a passing console-boot check for each. Both images contain 105
Debian packages. No graphical desktop, Windows runtime or mobile device support
is implemented at this milestone.

| Target | Build evidence | Passing boot evidence | Time to evidence |
|---|---|---|---|
| ARM64 build 1 | `arm64-build-run1.log` | `arm64-boot-run3-result.log` | 14.893 s |
| ARM64 build 2 | `arm64-build-run2.log` | `arm64-clean-build2-result.log` | 15.103 s |
| x86-64 build 1 | `amd64-build-run3.log` | `amd64-boot-run3-result.log` | 12.014 s |
| x86-64 build 2 | `amd64-build-run4.log` | `amd64-boot-run4-result.log` | 11.223 s |

Evidence files are under `evidence/`; complete serial logs accompany the result
logs. Timing starts after QEMU launch and ends at the boot-evidence marker. These
single-run timings are diagnostics, not desktop or physical-hardware benchmarks.

## Environment and acceptance scope

The host is macOS ARM64. An official Debian ARM64 VM, checksum-verified against
`config/builder.lock`, created the images. Native ARM64 and emulated amd64 package
execution were checked. The VM was shut down after export. Docker Desktop could
not start; the QEMU fallback worked without changing the host's system packages.

Target packages resolve from Debian snapshot `20261103T000000Z` with APT signature
and package-hash verification retained. Builder provisioning has a separate
fixed snapshot source list. Revalidation confirmed the installed builder tools
against that source list without upgrades. See `builder-snapshot-revalidation.log`
and the builder package inventories.

Each boot check verified the five payload checksums before execution and used
QEMU 11.1.2, TCG, two vCPUs, 1024 MiB RAM, no guest network and snapshot disk mode.
Acceptance required the expected machine architecture, NovaOS identity, memory
data and an empty failed-unit report at the evidence checkpoint. The check then
terminated its test VM. Later service health, suspend and sustained workloads are
outside this checkpoint and remain future validation work.

These are direct-kernel QEMU fixtures: kernel, initramfs and an ext4 root image.
They are not standalone installer ISOs and do not establish UEFI, Secure Boot,
encryption, recovery or physical-device support.

## Rebuild comparison

For each architecture, kernel, initramfs, package inventory and build configuration
hashes match between clean rootfs builds. The ext4 hashes differ. Random filesystem
metadata and remaining installation state have not been fully normalized, so
byte-for-byte image reproducibility is not claimed. The hash differences are
recorded in `arm64-rebuild-hash-diff.txt` and `amd64-rebuild-hash-diff.txt`.

Each root image has a logical size of 1536 MiB. That allocation is not a measured
installed-payload size or a minimum storage requirement. Boot memory data is saved
but has not been promoted to an idle-memory claim. M2 must define repeated,
steady-state measurement and separate cache, kernel and process usage.

## Resolved failures and regression protection

- Foreign architecture setup initially lacked `arch-test`. Provisioning now
  includes it and checks both architecture execution paths.
- Interactive background package jobs stopped on terminal input. Detached builds
  with null stdin completed; the abandoned attempt remains explicitly cancelled.
- Guest ownership preservation failed on the macOS share. Exports now omit host
  ownership preservation, and payload checksums verify the copied bytes.
- The first ARM64 boot checks rejected journal prefixes and interleaved systemd
  status output. The parser now reads the evidence service's stream while retaining
  panic checks and failed-unit validation. Regression cases cover prefixed output,
  benign interleaving and actual failed-unit data.
- Cleanup now refuses symlinked or unexpected paths and mounted root directories.
  A real tmpfs mount test proved refusal, preservation of a marker file, and
  successful cleanup after unmounting. The cleanup integration changes no image
  content.

Eight Rust tests cover architecture handling, CLI misuse, absent artifacts,
checksum tampering, manifest traversal/duplicates, symlinked payloads, and boot-log
validation. Negative checksum tests deliberately print a checksum failure before
the test passes. Formatting and Clippy checks are required as well.

## Source provenance and next checkpoint

The image-producing inputs are recorded in `image-source-inputs.sha256`, with the
initial source commit in `source-commit.txt`. Subsequent repository changes add
the corrected verifier, provisioning, cleanup protection and evidence. The Git
history separates those changes; the source archive includes the final code and
the verification records, not the raw disks or builder VM.

M2 is the next milestone: establish a repeatable console baseline before adding
graphics, then carry the same measurement discipline into M3. Desktop memory
budgets, Windows support, the C++ application SDK and mobile support remain open.

