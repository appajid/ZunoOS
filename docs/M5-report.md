# ZunoOS M5 Application Contract Verification

Native application lifecycle and trusted file grants

12 November 2026 | Verified QEMU prototype results

M5 passes on x86-64 and ARM64. A bounded manifest contract installs the C++ Settings sample, a Rust runtime manages its lifecycle, and a separate trusted picker grants read-only access to one selected document. Six measured boots verify authorization, cancellation, process cleanup, saved-state restoration and denial outside the grant.

### Median results

| Metric | x86-64 | ARM64 |
| --- | --- | --- |
| Initial OS RAM MiB | 209.33 | 142.81 |
| RAM after file interaction MiB | 217.58 | 150.62 |
| RAM after lifecycle recovery MiB | 218.11 | 150.71 |
| C++ app warm PSS MiB | 9.627 | 9.714 |
| Rust broker warm PSS MiB | 0.633 | 0.551 |
| First app frame seconds | 16.38 | 20.64 |

Three measured boots per architecture, each with three samples per RAM phase. RAM is (MemTotal minus MemAvailable) / 1024; PSS is proportional process memory. These measures overlap and must not be added. First frame is a guest Wayland callback under CPU emulation, not firmware-to-desktop latency on physical hardware.

### Accepted scope

The cohort contains 54 RAM snapshots, 30 scanouts, 12 approved file reads, 36 direct-path denials, 48 authorization probes, six cancellations, six pending-request revocations and 18 additional stop/restore cleanup cycles. Two ordinary boots and two excluded warm-ups are separate from measured statistics.

This accepts a single-app contract prototype. It does not establish an app store, general file browser, complete desktop, hostile-code sandbox, physical-device performance, Windows compatibility or mobile support.

## 1 The trusted file picker

![ARM64 measured run 1 showing the separate trusted read only picker](../evidence/m5/arm64-run1-picker.png)

Pressing O in the sample app requests a file. The broker starts this C++ picker under the trusted desktop identity. Enter approves welcome.txt; Escape cancels. The app runs under a different UID and cannot approve its own request.

### One selected document

The broker opens the curated document with no symlink following and transfers a read-only descriptor with SCM_RIGHTS. The app validates one received descriptor, regular-file type, access mode and a 64 KiB size ceiling. It reads at most 80 display bytes, tests that writing fails, then closes the descriptor. Independent /proc checks confirm that no document descriptor remains.

Direct opens of welcome.txt, private.txt and link.txt fail inside the app namespace, including after a successful grant. Public runtime files remain readable; the test establishes a scoped document boundary. The picker currently lists one fixed file, rather than browsing arbitrary locations.

## 2 Manifest lifecycle and permission contract

| Field | Version 1 contract |
| --- | --- |
| schema | 1 |
| id and version | org.zunoos.Settings and 1 |
| architecture | amd64 or arm64 matching the runtime |
| executable | zuno-settings |
| permission | file.open.readonly |
| sha256 | 64 lowercase hexadecimal digits |

The ASCII manifest is limited to 4096 bytes and exactly seven unique fields. Unknown fields, duplicates, missing values, unsupported IDs/versions/permissions, traversal and invalid digests are rejected. The schema is implemented by app-runtime/src/manifest.rs and documented in docs/M5-design.md.

### Install and lifecycle

The root-managed installer accepts root-owned regular files without group/other write access. It copies into a staging directory, hashes the copied executable, syncs files and directory, then atomically renames to the fixed install path. Reinstallation requires identical manifest bytes and a valid installed payload. Launch verifies the installed digest before invoking a fixed systemd unit. A hash checks integrity, not publisher authenticity.

The sample app runs as locked UID 993. Stop removes its process; restore launches a new instance. An atomically saved open counter survives. File descriptors and approvals do not survive: a restored app requires fresh approval. Three extra stop/restore cycles per boot verify old-process cleanup while the compositor and services remain alive.

### Broker boundary

The Rust broker uses kernel SO_PEERCRED: UID 993 requests, while trusted desktop UID 996 selects or cancels. It allows one pending request, bounds messages to 128 bytes, configures 250 ms per-connection read/write waits and a 30-second selection timeout, and revokes a pending request on app disconnect. Socket readability is not authorization. Broker restart UX and exhaustive hostile-wire testing remain future work.

The broker is a trusted root process. The app uses a separate systemd mount namespace with protected document storage, read-only system files, protected homes, private devices/tmp, no capabilities and Unix-socket-only address families. The compositor and same-UID desktop processes are trusted; this is not comprehensive Wayland or application isolation.

## 3 Footprint and resource gates

| Metric | x86-64 | ARM64 |
| --- | --- | --- |
| Occupied ext4 MiB | 930.64 | 946.69 |
| Allocated image MiB | 1536 | 1536 |
| Debian runtime packages | 321 | 318 |
| C++ app executable KiB | 55.40 | 67.29 |
| Rust runtime and broker KiB | 418.43 | 386.27 |

No additional Debian runtime package names or versions are introduced compared with M4. The Rust runtime has no third-party crates; the C++ app/picker reuse Wayland, Cairo, libdbus and fonts. The same stripped C++ executable serves the sample and the trusted picker. The picker is transient and absent from settled RAM windows; its transient peak RAM is not measured. Portal and lifecycle handling share one Rust executable.

The bundle and picker copies are included in the golden image. First boot installs another small executable copy in the snapshot; the occupied ext4 figure describes the offline image before this installation. Compiler roots, SDKs, toolchains and raw disks are excluded from the source download. The 1536 MiB image allocation is a fixture size, not a minimum installation size.

### Preset acceptance gates

Every measured RAM window remains below 500 MiB, with warm/recovery growth below 20 MiB from its initial phase. The largest within-window range is 0.17 MiB, below the 5 MiB gate. The lowest idle plus I/O-wait CPU fraction is 97.77 percent, above 95 percent. App PSS stays below 24 MiB and broker PSS below 8 MiB. Each sampled app, broker, platform service and compositor has one thread; each surface uses at most two SHM buffers.

### Measurement limits

MemAvailable estimates memory available without swapping and excludes guest-reserved memory. PSS apportions shared pages. Small collectors are included in RAM windows; PSS scans, fault injection and lifecycle changes are outside those windows. Cache state, emulator scheduling and other host activity affect results. Three boots provide observed ranges, not confidence intervals or long-duration leak proof.

The app and picker have separate writable font cache directories under the read-only system policy. The app has a private state directory. These remain small fixture resources; persistent state migration, storage exhaustion and power-cut recovery have not been validated.

## 4 Individual runs tests and fixes

| Target | Run | Initial MiB | Warm MiB | Recovery MiB | Frame sec |
| --- | --- | --- | --- | --- | --- |
| x86-64 | 1 | 218.72 | 220.71 | 215.25 | 15.74 |
| x86-64 | 2 | 209.33 | 217.58 | 218.11 | 16.38 |
| x86-64 | 3 | 207.84 | 215.12 | 223.36 | 16.39 |
| ARM64 | 1 | 138.23 | 142.45 | 150.71 | 21.26 |
| ARM64 | 2 | 142.81 | 150.62 | 144.55 | 20.64 |
| ARM64 | 3 | 164.30 | 168.67 | 168.56 | 20.47 |

### Integration proof

Every measured boot checks installation/idempotence, rejection of forged permission and symlink manifests, rejection of a tampered installed executable, unrelated-UID lifecycle denial and eight role/version/path/approval probes. Actual USB keyboard input approves and cancels the picker. The app reads through the descriptor, cannot write it and cannot open protected paths. Restore changes app PID while keeping the saved counter. Pending app exit cancels the picker. Final Escape closes the app while the compositor and broker remain active.

### Regression and evidence checks

Ten Rust runtime tests, including Linux symlink rejection, pass on each target. Five platform model tests also pass on each target. Eight host tests, nine M2 evidence tests, 24 M3 evidence tests, 26 M4 evidence tests and 30 M5 evidence tests pass: 112 distinct cases. C++ uses warnings as errors. Rust formatting and Clippy pass. Each guest also reruns M4 protocol and permission diagnostics, including 1000 GetState calls.

The independent audit re-parses closed serial streams, checks source/image/log/pixel hashes and verifies visible document/restored-state changes. Negative controls reject an altered RAM record and a corrupt picker PNG. The download is independently audited again after extraction.

### Issues fixed before acceptance

An initial C++ warning was corrected. The first full pilot was rejected for unwritable Fontconfig caches; app and picker now have separate writable caches. A stricter ARM64 pilot then exposed an x86-specific O_NOFOLLOW constant: the correct per-target value is now used, checked against compiler headers and covered by a Linux symlink regression test. A picker focus bug was also fixed so Tab/Enter cancellation sends an explicit cancel; ordinary boots verify it and pointer approval. Corrected pilots and fresh final images precede the accepted cohort. Rejected attempts remain in evidence/m5-development.

## 5 Reproduction and remaining scope

Both targets use QEMU 11.1.2 TCG, two vCPUs, 1024 MiB RAM, 1024 by 768, virtio GPU/block, USB keyboard/tablet, no guest network and direct kernel/initramfs boot. x86-64 uses q35 and CPU max; ARM64 uses virt and cortex-a72. The host is an Apple M2 Max with 12 logical CPUs and 32 GiB RAM. Snapshot disks preserve golden images.

The disposable builder is powered off before the final sequential cohort. Each target has an ordinary boot without verification injection and one full excluded warm-up. Three measured boots per target alternate architectures. Each waits 60 seconds before three initial samples five seconds apart, then uses ten-second waits before three warm and three recovery samples. Checksum reads warm host caches; other host activity is uncontrolled and load averages are saved.

### Build and verify

Inside the disposable Linux builder, replace ARCH with arm64 or amd64. Use fresh output paths and follow docs/builder.md to export fixtures and sidecars. The runtime package snapshot stays pinned.

```sh
sh scripts/build-m5.sh compile ARCH
sh scripts/build-m5.sh image ARCH /var/tmp/zuno-m5-final-ARCH
sh scripts/audit-m5-image.sh ARCH /var/tmp/zuno-m5-final-ARCH
```

On the host, with build/m5-verified-ARCH for both architectures and the builder stopped:

```sh
cargo build --release --locked
python3 scripts/run-application-suite.py evidence/m5-repeat
python3 scripts/audit_application.py evidence/m5-repeat --self-test
```

### Provenance

Verification source commit: 5712628a468ef6ef304bd74255d9ad95d4d682a7. The source archive contains manifests, implementation, immutable input fingerprints, binary/package inventories, build/test logs, raw serial traces, scanouts, JSON and CSV. Read-only audits verify native ELF targets, policy, locked accounts, dependencies, branding and ext4 occupancy. Post-suite checks verify unchanged golden images. Frozen inputs do not establish bit-for-bit image reproducibility.

### Remaining work

M6 shell features, authenticated login, arbitrary app IDs and file locations, signed packages, upgrades/uninstall, a general app store, broad sandboxing, broker restart UX, persistent state migration, accessibility, touch/rotation, physical hardware, mobile devices and Windows/Mac compatibility remain later gates. The M4 preference remains ephemeral and has no system-wide animation effect. No release date is committed.

[Systemd filesystem namespace controls](https://www.freedesktop.org/software/systemd/man/257/systemd.exec.html)
