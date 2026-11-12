# ZunoOS M4 Native App Verification

Rust service and versioned IPC on x86 64 and ARM64

12 November 2026 | Verified QEMU prototype results

M4 passes on both architectures. A native C++ Settings app edits a preference owned by an independent, unprivileged Rust service over typed D-Bus IPC. Six measured boots verify valid and invalid requests, access control, visible state changes, responsive timeouts, service restart recovery and clean logout.

### Median results

| Metric | x86-64 | ARM64 |
| --- | --- | --- |
| Initial RAM estimate MiB | 195.41 | 142.88 |
| RAM after interaction MiB | 202.34 | 143.23 |
| RAM after recovery MiB | 205.62 | 144.07 |
| Rust service PSS MiB | 0.854 | 0.741 |
| GetState p95 round trip ms | 1.887 | 2.306 |
| First frame callback seconds | 15.89 | 21.90 |

Three measured boots per architecture. Each RAM phase uses the median of three samples. Latency is the median of the three per-boot nearest-rank p95 values, each from 1000 sequential GetState calls on an authenticated connection. This is an emulator workload, not a physical-device latency guarantee.

### Accepted scope

The cohort contains 54 RAM snapshots, 6000 timed calls, 132 successful GUI writes, 18 scanouts and six pause/crash recovery sequences. Two ordinary preview boots confirm that fault injection is disabled without the verification flag. Two full warm-ups are excluded from statistics.

RAM means (MemTotal minus MemAvailable) / 1024 and excludes guest-reserved RAM. The reduced-motion value is an ephemeral preference API demonstration; persistence and system-wide animation behavior are not implemented. A complete desktop, Windows apps and mobile hardware remain later gates.

## 1 The native Settings app

![ARM64 measured run 1 after service crash recovery and a successful write](../evidence/m4/arm64-run1-recovery.png)

This is a guest DRM/KMS scanout from the C++20 app, with the supplied ZunoOS symbol. The switch reflects a validated service reply, rather than an optimistic local toggle.

### Interaction and recovery

Space or a pointer click requests a change. The app permits one pending call, integrates Wayland and D-Bus descriptors in one poll loop and has no permanent polling timer or worker thread. A configured 250 ms deadline bounds waiting for an unavailable service; scheduling can add delay. Keyboard focus and drawing remain active while the service is paused.

### Lifecycle

A timed-out mutation may still execute. Retry reads the authoritative state; it does not repeat the mutation. On a stale revision or changed service instance, the app refreshes state before another explicit write. The measured app process survives the service crash. Pointer, Escape and Tab/Enter logout are tested on both targets.

## 2 IPC contract and process boundary

The system-bus name and interface are org.zunoos.Platform1, at /org/zunoos/Platform1. The XML contract is in platform/org.zunoos.Platform1.xml and is available through standard D-Bus introspection.

| Method | Input | Output |
| --- | --- | --- |
| Ping | empty | u version 1 |
| GetState | empty | t epoch, u revision, b value |
| SetReducedMotion | b value, t epoch, u expected revision | t epoch, u revision, b value |

D-Bus t, u and b denote unsigned 64-bit, unsigned 32-bit and Boolean values. The standard Introspect method returns the XML as a string. Typed messages avoid a shared C++/Rust struct ABI.

### State consistency

Each service instance obtains a nonzero random 64-bit epoch. Writes compare both epoch and revision before mutation. Same-value writes are idempotent; stale epochs, stale revisions and revision exhaustion have explicit errors. Restart resets the in-memory preference and changes the epoch, so an old client cannot silently apply a stale write to a new instance.

### Permissions

The app and Weston run as the locked zuno user; the service runs as the separate locked zuno-platform account. D-Bus policy allows desktop calls and restricts ownership of the service name among unprivileged users to the service account. A third identity, zuno-denied, verifies denial of calls and name ownership, including attempts to address the service by its unique bus name. Root is trusted for administration and tests.

### Small implementation

The Rust service has no third-party Rust crates. A small unsafe FFI bridge reuses the existing libdbus C API, with scoped message/connection ownership and exact signatures. The service blocks waiting for messages when idle. The C++ app reuses Wayland, Cairo and libdbus already present in M3. Neither a browser runtime nor a full desktop toolkit is introduced.

Systemd applies a 32 MiB service memory ceiling, four-task limit, read-only system protection, private devices/tmp, protected homes, no new privileges and Unix-socket-only address families. These are bounded prototype controls, not certification of a hostile-application sandbox.

## 3 Footprint and performance interpretation

| Metric | x86-64 | ARM64 |
| --- | --- | --- |
| Occupied ext4 MiB | 930.12 | 946.21 |
| Allocated image MiB | 1536 | 1536 |
| Debian packages | 321 | 318 |
| C++ app executable KiB | 47.27 | 67.14 |
| Rust service executable KiB | 330.42 | 322.27 |
| Diagnostic CLI KiB | 22.54 | 66.45 |
| C++ app warm PSS MiB | 9.56 | 9.62 |
| M4 minus M3 initial RAM MiB | +0.05 | +1.65 |

No additional Debian runtime packages were installed compared with M3. Stock Weston still brings backend/media/Mesa libraries on disk; M4 does not remove package dependencies to obtain smaller figures. Compiler roots, Rust/C++ toolchains and headers remain outside runtime images. The diagnostic CLI and verification collector are development components included in the measured footprint.

Every service/app/compositor process sample reports one thread. Service PSS stayed below the 8 MiB gate; the largest measured service PSS increase after 1000 calls was 5 KiB, below 2048 KiB. The largest within-window RAM range was 0.21 MiB, below 5 MiB. The lowest measured idle plus I/O-wait CPU fraction was 97.71 percent, above the 95 percent gate.

### Memory accounting

Linux MemAvailable is an estimate of memory available without swapping. PSS apportions shared pages and is a process diagnostic, not whole-system RAM. Kernel memory, cache and PSS overlap and must not be summed. Each window includes its small collector. The 1536 MiB image allocation is a development fixture size, not a minimum installation size.

### Comparison limits

The M3 comparison uses separate cohorts on the same virtual-device profile. Boot-to-boot variation, cache state and the new service affect the result; the delta is not an isolated causal estimate of Rust overhead. Three boots provide observed ranges, not confidence intervals or tail-latency guarantees. First frame is a guest Wayland callback, not physical presentation or firmware-to-desktop latency.

## 4 Individual runs and tests

| Target | Run | Initial MiB | Warm MiB | Recovery MiB | IPC p95 ms |
| --- | --- | --- | --- | --- | --- |
| x86-64 | 1 | 193.75 | 199.69 | 206.04 | 1.887 |
| x86-64 | 2 | 198.70 | 202.99 | 205.62 | 1.504 |
| x86-64 | 3 | 195.41 | 202.34 | 202.56 | 6.722 |
| ARM64 | 1 | 143.80 | 143.23 | 144.07 | 2.280 |
| ARM64 | 2 | 137.84 | 140.38 | 144.05 | 2.306 |
| ARM64 | 3 | 142.88 | 149.23 | 148.95 | 2.778 |

### Protocol and authorization

Each measured boot passes 18 check categories: version/introspection, write/read, stale revision/epoch, idempotence, wrong type, extra/missing arguments, unknown method/object/interface, unchanged state after rejection, restoration, name-ownership denial, 1000 round trips, unauthorized calls and unique-name bypass denial. Latencies are recorded after the timed loop, so console printing is outside the measured calls.

### Failure and GUI proof

Every boot verifies focus/drawing while a service call is pending, timeout handling, read-back of a late write, SIGKILL/restart with a new epoch, stale-instance rejection, an explicit new write and successful logout. Independent final CLI reads agree with GUI state. The same GUI PID survives; the service PID changes. Scanout checks verify the control background away from the cursor, including its state after recovery.

### Regression and evidence checks

Five Rust state-model tests pass on both Linux targets. Eight Rust host tests, nine M2 analysis tests, 24 M3 analysis tests and 26 M4 evidence tests pass: 72 distinct test cases. C++ builds treat warnings as errors. Rust formatting checks and host-tool Clippy pass. The audit re-derives every record and latency summary, verifies log/pixel hashes, and rejects an altered RAM record and a corrupt screenshot.

### Issues resolved

The first image build encountered a seatd link already created by Debian; link setup is now idempotent. The first ARM64 pilot reached the responsive timeout test but the collector omitted the event timestamp in its matcher; the matcher was corrected, and both pilots were rerun before fresh final builds. Disconnected bus descriptors are excluded from polling. Broker reconnection is not implemented; a bus restart requires a session restart.

Rejected/diagnostic attempts remain in evidence/m4-development. A short passing suite does not establish absence of all bugs or long-duration leak freedom.

## 5 Measurement and reproduction

The builder is powered off for the sequential cohort. Each architecture first passes an ordinary boot without test injection, then a full excluded warm-up. Three measured boots per target alternate architectures and use pointer, Escape and Tab/Enter logout.

Each measured boot waits 60 seconds after frame/state readiness, then emits three RAM/CPU samples five seconds apart. PSS and protocol stress follow that window. After 21 successful GUI writes, a ten-second wait precedes three warm samples. Pause/crash recovery and a final write are followed by another ten-second wait and three recovery samples. PSS scans and fault injection stay outside RAM windows.

Both targets use QEMU 11.1.2 TCG, two vCPUs, 1024 MiB, 1024 x 768, virtio GPU/block, USB keyboard/tablet, direct kernel/initramfs and no guest network. Host: Apple M2 Max, 12 logical CPUs, 32 GiB RAM. x86-64 uses q35/CPU max; ARM64 uses virt/cortex-a72. Snapshot disks preserve golden images. Checksum reads warm host caches; other host workloads are uncontrolled and load averages are recorded.

### Commands

In a fresh disposable Linux builder, replace ARCH with arm64 or amd64. Build and audit both, export to build/m4-verified-ARCH, then stop the builder. Include manifests and image-audit sidecars as documented in docs/builder.md.

```sh
sh scripts/build-m4.sh compile ARCH
sh scripts/build-m4.sh image ARCH /var/tmp/zuno-m4-final-ARCH
sh scripts/audit-m4-image.sh ARCH /var/tmp/zuno-m4-final-ARCH
```

On the host, with both QEMU targets and a new evidence directory:

```sh
cargo build --release --locked
python3 scripts/run-native-suite.py evidence/m4-repeat
python3 scripts/audit_native.py evidence/m4-repeat --self-test
```

### Provenance and scope

Verification source commit: 3439a15df609dbb1057c79b22934fbc05bfcee73. The archive contains staged source fingerprints, binary hashes, package inventories, raw traces, native unit-test/build logs, scanouts, JSON, CSV and the executed runner snapshot. Image audits compare production bytes, accounts, policy and branding; post-suite checks verify unchanged golden images. Frozen inputs do not establish bit-for-bit image reproducibility.

Physical hardware, acceleration, mobile devices, touch/rotation, text entry/IME, accessibility, multiple windows, durable settings, system-wide reduced-motion effects, broker restart validation, hostile-wire fuzzing, authenticated login and Windows/Mac application compatibility remain unverified. Fault injection requires zuno.m4=verify; ordinary preview boots disable the collector.

[D-Bus connection API](https://dbus.freedesktop.org/doc/api/html/group__DBusConnection.html)

[D-Bus typed message API](https://dbus.freedesktop.org/doc/api/html/group__DBusMessage.html)
