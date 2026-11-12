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
8. Export completed artifacts and verify them on the host with `zuno verify`.
   Bulk writes through the macOS 9P share stalled during M2. Use the verified
   localhost HTTP procedure below for raw images; keep the share for source and
   small evidence files. Guest ownership need not be preserved on host files;
   ownership inside the ext4 image is unchanged.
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


## Verified localhost export fallback

In QEMU's monitor (Ctrl-A then C), add the forwarding rule:

```text
hostfwd_add net0 tcp:127.0.0.1:18080-:8080
```

Return to the guest console with Ctrl-A then C. If a shared-folder write has
blocked the guest, restart only the disposable builder first. Serve a directory
containing just the intended artifact directories, for example:

```sh
python3 -m http.server 8080 --bind 0.0.0.0 --directory /var/tmp/zuno-m2-export
```

The host forwarding endpoint is restricted to 127.0.0.1. Fetch artifacts to new
partial filenames using `curl -f --max-time 120`; fetch the matching SHA256SUMS,
then verify every payload with `zuno verify` before using the image. Replace
existing fixtures only after a complete transfer. Stop the HTTP server and shut
down the builder before performance measurement. M2 used this procedure and
verified both exported filesystems and payload manifests.

## M3 graphics builds

Use the frozen entry point for graphics work. It copies source, configuration,
assets and the selected native binary into a private staging directory before
the long build begins; editing a shared shell script during execution is unsafe.
Compiler roots are separate from runtime roots. Replace ARCH with arm64 or amd64.

```sh
sh scripts/run-frozen-build.sh compile ARCH
sh scripts/run-frozen-build.sh image ARCH /var/tmp/zuno-m3-final-ARCH
sh scripts/audit-graphics-image.sh ARCH
```

Both image directories must be fresh. For asynchronous builder jobs, use
`setsid` and redirect stdin from `/dev/null` as well as stdout/stderr to a log.
The compiler build needs only the existing mmdebstrap and foreign-architecture
execution prerequisites; it resolves its development packages from the pinned
snapshot, outside the runtime root.

The read-only audit checks native ELF architecture, source/configuration and
branding byte comparisons, locked accounts, runtime dependency resolution,
compiler/desktop package absence and ext4 occupancy. It mounts with `ro,noload`
and verifies all payload hashes both before and afterward. Do not inspect an
artifact with a read/write mount and then reuse its old checksum manifest.

Export the five manifest payloads and SHA256SUMS to `build/m3-verified-ARCH`.
Retain the image audit, filesystem header, source manifests and package inventory
as evidence. Stop the HTTP server and power off the builder before the cohort.

```sh
cargo build --release --locked
python3 scripts/run-graphics-suite.py evidence/m3-repeat
python3 scripts/audit_graphics.py evidence/m3-repeat --self-test
```

Use a new evidence directory. Copy each image's SHA256SUMS to
`ARCH-image-SHA256SUMS` in that directory before analysis; the accepted report's
directory also includes environment metadata and image audits. The suite uses
QEMU TCG, direct kernel/initramfs, a virtio GPU, USB keyboard/tablet, no network
and snapshot-mode disks. Its two warm-ups are excluded, followed by six measured
boots and two expected compositor-failure boots. This accepts only the QEMU
hardware profile, not physical display/input support.

## M4 native app and service

M4 uses the same hardware and pinned Debian runtime inputs. In the disposable
Linux builder, use a 24 GiB scratch disk and adequate compiler RAM (this run used
3 GiB). These are builder resources, not ZunoOS minimum requirements. Foreign
amd64 execution on the ARM64 builder must pass arch-test first.

```sh
sh scripts/build-m4.sh compile ARCH
sh scripts/build-m4.sh image ARCH /var/tmp/zuno-m4-final-ARCH
sh scripts/audit-m4-image.sh ARCH /var/tmp/zuno-m4-final-ARCH
```

ARCH is arm64 or amd64. Compiler roots are retained under task-specific
`/var/tmp/zuno-compiler.m4-ARCH` directories for fast iterations. Their marker
files must match the requested architecture. Runtime images are built in fresh,
separate roots with no compiler or SDK packages. Every invocation stages immutable
source inputs before running lengthy commands. Use fresh image output paths.

Export these files into `build/m4-verified-ARCH`: vmlinuz, initrd.img, rootfs.ext4,
packages.tsv, build.env, SHA256SUMS, BINARIES.sha256, source-inputs.sha256,
image-audit.json, filesystem-header.txt and libraries.txt. Verify the five payload
hashes. Stop the localhost transfer server and power off the builder before tests.

```sh
cargo build --release --locked
python3 scripts/run-native-suite.py evidence/m4-repeat
python3 scripts/audit_native.py evidence/m4-repeat --self-test
```

The suite automatically copies the image manifests/audit sidecars into its fresh
evidence directory. It runs ordinary preview boots, excluded warm-ups and three
measured boots per architecture. Each measured boot includes native protocol and
permission checks, 1000 timed calls, GUI writes, pause/timeout reconciliation,
service crash/restart and logout. Fault injection requires the explicit
`zuno.m4=verify` kernel parameter; ordinary preview boots disable the collector.

The standalone `test_native.py` accepts architecture, image directory, evidence
directory and label. Its analysis-only `validate` function rechecks raw serial
proof; `audit_native.py` adds pixel, image-manifest and source integrity checks.
The test CLI and collector are development-fixture components included in the
reported footprint. Runtime service policy and public XML live in
`config/platform` and `platform/org.zunoos.Platform1.xml`.

## M5 application contract

M5 reuses the pinned M4 compiler roots, adding no runtime packages. The build
stages app-native and app-runtime plus all inherited production inputs. Both
Rust runtime/model tests and warning-as-error C++ builds run in each native
architecture compiler root. Do not edit an active build script; finish the job,
freeze the source revision and start new jobs for changed inputs.

```sh
sh scripts/build-m5.sh compile ARCH
sh scripts/build-m5.sh image ARCH /var/tmp/zuno-m5-final-ARCH
sh scripts/audit-m5-image.sh ARCH /var/tmp/zuno-m5-final-ARCH
```

Use fresh image paths. Export vmlinuz, initrd.img, rootfs.ext4, packages.tsv,
build.env, SHA256SUMS, BINARIES.sha256, source-inputs.sha256, image-audit.json,
filesystem-header.txt and libraries.txt to build/m5-verified-ARCH. Keep compiler
package/source manifests as evidence. Stop the transfer server and power off the
builder before the sequential cohort.

```sh
cargo build --release --locked
python3 scripts/run-application-suite.py evidence/m5-repeat
python3 scripts/audit_application.py evidence/m5-repeat --self-test
python3 scripts/test_application_analysis.py
```

The suite uses ordinary boots, full excluded warm-ups and six measured boots.
The collector requires zuno.m5=verify; ordinary boots disable test injection but
still install and launch through the contract. Ordinary tests cancel via
Tab/Enter and approve by pointer. Full boots approve by keyboard and pointer,
cancel by Escape, check denied access and saved-state restoration, revoke a
pending request on app stop and verify three extra cleanup cycles. See
M5-design.md for budgets, trust assumptions and intentionally limited scope.

The application bundle is installed at first boot inside the snapshot, not in
the golden image. The trusted broker uses a root-owned Unix socket directory
and kernel peer identities. The app's document boundary is enforced by a systemd
mount namespace and UID separation; do not interpret the prototype as a full
hostile-application sandbox or a mobile-ready runtime.

## M6 desktop shell increment

M6 stages desktop-native and desktop-runtime along with inherited inputs. The
C++ executable serves the launcher, Settings and picker roles; a small diagnostic
checks privileged shell-role denial. The private Weston 14 protocol and license
are retained. Native runtime/model tests and C++ warning-as-error builds run in
both architecture compiler roots, outside the runtime images.

```sh
sh scripts/build-m6.sh compile ARCH
sh scripts/build-m6.sh image ARCH /var/tmp/zuno-m6-final-ARCH
sh scripts/audit-m6-image.sh ARCH /var/tmp/zuno-m6-final-ARCH
```

Use fresh image paths. Export vmlinuz, initrd.img, rootfs.ext4, packages.tsv,
build.env, SHA256SUMS, BINARIES.sha256, source-inputs.sha256, image-audit.json,
filesystem-header.txt and libraries.txt into build/m6-verified-ARCH. Preserve
compiler inventories/source manifests. Stop the localhost transfer server and
power off the builder before the sequential suite.

```sh
cargo build --release --locked
python3 scripts/run-desktop-suite.py evidence/m6-repeat
python3 scripts/run-window-buttons-suite.py evidence/m6-repeat
python3 scripts/audit_desktop.py evidence/m6-repeat --self-test
python3 scripts/test_desktop_analysis.py
```

The suite runs ordinary workflow boots without injection, full excluded warm-ups
and six measured boots alternating architectures. Verification requires
zuno.m6=verify. Initial samples have the launcher without Settings; warm/recovery
samples include Settings. The scripted workflow uses Enter, F10, Space, M,
explicit Alt/Tab selection, a trusted file picker, pointer move/resize, Escape,
relaunch, pointer close and launcher Stop. In the two-window profile, hold Alt,
tap Tab twice and release Alt to select Settings. Explicit keyboard switching is
also used after closing picker/app windows; automatic focus is not assumed.

The auditor re-derives window position from close-control scanout pixels and
checks resize dimensions against compositor configure events. It checks both
ordinary and measured scanouts and rejects altered RAM or a corrupt image.
M3 comparison is historical and includes different workloads. See M6-design.md
for budgets, one-output limits and trust assumptions. The prototype retains a
trusted root broker and desktop identity; it is not a full hostile-app sandbox.

M6 explicitly disables the unused stock on-screen keyboard with an empty
[input-method] path. Text input/IME remains a future gate. The harness and audit
reject helper startup, in addition to font-cache errors. The rejected initial
acceptance attempt remains under evidence/m6-attempt1 and contributes no measured
figures. Always use the manifests from the accepted final cohort.

The minimum-size resize check drags below the declared limit and requires a
640 by 600 resulting Settings window. The client clamps normal configure
suggestions because Weston may suggest dimensions below min_size. Visual QA
also verifies the footer below the document card. The earlier functional cohort
under evidence/m6-before-layout-fix is preserved but excluded from final results.

## M7 optional Windows application proof

M7 targets x86-64 only and derives a separate optional image from the verified
M6 desktop fixture. ARM64 and M6 golden images remain unchanged. In the disposable
Linux builder, stage the official installer at cache/m7/7z2606-x64.exe and verify
its SHA256 against config/windows/app.lock.json. Use the exact release URL:

```sh
mkdir -p cache/m7
curl -fL https://github.com/ip7z/7zip/releases/download/26.06/7z2606-x64.exe -o cache/m7/7z2606-x64.exe
sh scripts/build-m7.sh VERIFIED_M6_AMD64_DIR FRESH_M7_DIR
sh scripts/audit-m7-image.sh VERIFIED_M6_AMD64_DIR FRESH_M7_DIR
```

The script verifies the baseline checksums, copies it to a fresh 3072 MiB
fixture, installs wine64 and fonts-wine with --no-install-recommends from the
pinned snapshot, removes downloaded indexes, and installs the test-only unit.
No Windows code runs as root. The unit is not enabled for ordinary boot. No
existing package version or first-party C++/Rust payload is changed.

Export vmlinuz, initrd.img, rootfs.ext4, packages.tsv, base-packages.tsv,
package-sizes.tsv, build.env, SHA256SUMS, base-SHA256SUMS, source-inputs.sha256,
image-audit.json, account-status.txt, filesystem-header.txt and wine-version.txt
to build/m7-verified-amd64. Stop the transfer server and power off the builder.

```sh
python3 scripts/run-windows-suite.py evidence/m7-repeat
python3 scripts/audit_windows.py evidence/m7-repeat --self-test
python3 scripts/test_windows_analysis.py
```

The ordinary native workflow runs without collector injection. Three subsequent
snapshot boots use zuno.m7=verify and fresh Wine prefixes. Real guest input saves
and reopens a ZIP; the installed Windows tool extracts it and Linux cmp checks
the document. The host independently parses the actual exported ZIP bytes.
Vendor uninstall, registration absence, failed removed-app launch, data retention
and zero Wine processes are checked. Explicit profile reset preserves the files
outside the prefix before deletion and is measured separately from uninstall.

The original 128 MiB aggregate Wine PSS target is unmet and remains an open
optimization item. M7 is a functional proof with that footprint limitation, not
a claim of passing every original resource target. See M7-design.md for the
protocol amendments and M7-report.md for all four RAM phases, dependency/prefix
costs, initialization diagnostics and compatibility limits. Raw VM images,
compiler roots and downloaded vendor installers are excluded from the source ZIP.
