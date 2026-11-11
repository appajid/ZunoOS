# Disposable Linux builder

Docker Desktop on the initial macOS host reports that it cannot start. The
working fallback is a separate Debian ARM64 QEMU VM with a fresh writable overlay.
Only this ZunoOS repository is shared. There are no inbound port forwards.

1. Download the exact URL in `config/builder.lock` to a local cache. Verify the
   SHA-512 against the lock before using it. The start script repeats this check.
2. Run `sh scripts/start-builder.sh <base-image> <new-overlay> <arm64-UEFI-code>`.
   On the initial host the firmware is
   `/opt/homebrew/share/qemu/edk2-aarch64-code.fd`.
3. Complete Debian's first-boot console setup and set a temporary local root
   password. Log in as root. Do not reuse a personal or service password.
4. Mount the repository:
   `mkdir -p /mnt/zuno && mount -t 9p -o trans=virtio,version=9p2000.L zuno /mnt/zuno`.
5. Run `sh /mnt/zuno/scripts/setup-builder.sh`. Additional builder packages resolve
   from the fixed archives in `config/builder.sources.list`; actual installed
   versions are captured. The initial builder was provisioned before this source
   list was added, so the evidence must also record the snapshot revalidation.
   Byte-identical builder disk reproduction is not claimed.
6. Grow only the disposable guest disk:
   `growpart /dev/vda 1 && resize2fs /dev/vda1`.
7. Run each rootfs build in the foreground with a fresh output directory. For
   unattended jobs, use `setsid` with stdin redirected from `/dev/null`; shell
   background jobs can stop when package tools try to read the controlling TTY.
8. Copy completed output directories to `/mnt/zuno/build/` with
   `cp -r --sparse=always --no-preserve=ownership`. Guest root ownership cannot
   be preserved on the macOS share; filesystem ownership inside the image is
   unaffected. Verify checksums on the host with `zuno verify`.
9. Shut down the builder with `poweroff` after exports complete. The original
   pinned base image stays unchanged; the writable overlay is scratch state.

The target rootfs uses the fixed historical archive in `config/build.env`.
The builder is not a ZunoOS image and its memory, disk size and services do not
represent ZunoOS resource use. It has a development console login; generated
ZunoOS fixtures lock root and do not expose a network login.

## Console boot verification

```sh
cargo run --locked -- boot arm64 build/arm64-run1 evidence/arm64-boot-run1.log
cargo run --locked -- boot x86-64 build/amd64-run1 evidence/amd64-boot-run1.log
```

The host tool checks hashes, uses QEMU TCG with 2 vCPUs and 1024 MiB RAM,
disables networking and boots in snapshot mode. It refuses to overwrite evidence,
checks the serial report and terminates the test VM after a result or timeout.
The time to evidence is diagnostic and is not a desktop boot benchmark.

