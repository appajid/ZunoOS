# Build contract

## Inputs and trust

- Debian suite: `trixie`; archive snapshot: `20261103T000000Z`.
- Debian architectures: `amd64`, `arm64`. Product names: x86-64, ARM64.
- Rust targets: `x86_64-unknown-linux-gnu`, `aarch64-unknown-linux-gnu`.
- Components: `main` only for the QEMU console fixture. Real devices may need
  separately reviewed non-free firmware and corresponding redistribution terms.
- Immutable builder image URL and SHA-512 are in `config/builder.lock`.
- Archive package trust uses Debian signing keys and APT verification.
- The builder image checksum was obtained from Debian over HTTPS; detached
  signature verification is not claimed. Hash pinning detects input changes.
- Record resolved package versions, tool versions, source commit and output hashes.
- Do not use mutable `latest` URLs as locked build inputs.

## Output schema

Each architecture/run produces `vmlinuz`, `initrd.img`, `rootfs.ext4`,
`packages.tsv`, `build.env` and `SHA256SUMS`. Evidence additionally records the
source commit, invocation, builder package versions, exit status and serial log.
Only accepted evidence can advance a milestone.

## Reference configurations

Initial virtual fixtures use QEMU x86-64 `q35` or ARM64 `virt`, 2 vCPUs and 1024
MiB RAM, virtio block, serial console and no external network for boot testing.
Use TCG for cross-CPU runs; record acceleration for native runs. VM results are
not physical-device performance claims. Desktop reference hardware remains
unselected; no hardware certification is implied.

## Maintenance

Pinned snapshots are for reproducible development, not a security update policy.
Advance the snapshot intentionally, review package differences, rerun both
architectures and preserve the previous evidence. Never disable APT signatures
to work around a download failure. Never copy signing secrets into images.

