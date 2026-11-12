# ZunoOS M3 Graphics Verification

Native Wayland graphics on x86 64 and ARM64

12 November 2026 | Verified virtual-machine results

M3 passes for the ZunoOS graphics preview on both architectures. Six measured boots verify a visible native surface, keyboard and pointer actions, bounded redraws, settled memory and clean logout. Two additional boots verify cleanup after forced compositor failure. This accepts the graphics foundation, not a desktop OS release.

### Headline results

Medians across three measured boots per architecture. Each RAM value is the median of three snapshots within that phase.

| Architecture | Idle RAM MiB | After input MiB | First frame seconds |
| --- | --- | --- | --- |
| x86-64 | 195.36 | 200.34 | 12.62 |
| ARM64 | 141.22 | 141.81 | 16.17 |

RAM is the Linux estimate (MemTotal minus MemAvailable) / 1024, excluding guest-reserved RAM. First frame means the first Wayland frame callback measured from guest boot; it is not a physical presentation timestamp or a firmware-to-desktop measurement.

### Observed ranges

x86-64: idle 190.59 to 200.16 MiB, after input 199.92 to 205.02 MiB, first frame 12.27 to 12.62 seconds; ARM64: idle 134.32 to 141.89 MiB, after input 137.02 to 145.78 MiB, first frame 16.15 to 17.20 seconds.

### Acceptance scope

QEMU TCG software emulation, two virtual CPUs, 1024 MiB RAM and a 1024 x 768 virtual display. The suite includes 36 RAM snapshots in normal boots, six snapshots in the separate failure boots and 12 verified scanouts. Two warm-up boots are excluded. Physical machines, accelerated GPU performance, Windows applications and mobile behavior remain unverified.

## 1 The verified graphics session

![ARM64 measured run 1 after real keyboard and pointer input](../evidence/m3/arm64-run1-after.png)

The supplied ZunoOS symbol appears in the native C++ surface. The scanout above comes from the guest virtio GPU through DRM/KMS and Weston; it is not a host-rendered mockup.

### Interaction

Clicking the card or pressing Space changes its visible state. The tests deliver 21 actions per measured boot through QEMU virtual input devices, then verify changed screen pixels in the control itself. Logout is tested by pointer, Escape and Tab followed by Enter. The surface has a visible cursor and keyboard focus indication.

### Process boundary

Weston 14.0.2 uses the kiosk shell and Pixman renderer. It and the C++20 client run as the locked zuno user. seatd 0.9.1 brokers privileged seat access, and systemd supervises the session. Xwayland and a full desktop environment are not enabled. Rust provides the dependency-free artifact verifier.

## 2 Memory and disk footprint

| Metric | x86-64 | ARM64 |
| --- | --- | --- |
| Occupied ext4 MiB | 929.74 | 945.88 |
| Allocated image MiB | 1536 | 1536 |
| Installed Debian packages | 321 | 318 |
| First party executable KiB | 35.02 | 66.90 |
| Readable process PSS MiB | 44.66 | 43.58 |
| Configured RAM minus available MiB | 254.25 | 197.03 |
| M2 console RAM estimate MiB | 146.66 | 104.83 |
| M3 minus M2 RAM estimate MiB | +48.69 | +36.39 |

### Interpreting memory

Configured RAM minus available also counts the difference between the assigned 1024 MiB and Linux MemTotal. PSS sums readable process smaps_rollup entries after the initial RAM window; it is a diagnostic subset, not whole-system RAM. Cache, shared pages, kernel structures and PSS overlap and must not be added together. CPU figures include idle plus I/O-wait ticks, not energy measurements.

### Keeping the running session small

The surface blocks in Wayland dispatch while idle and draws only when content or geometry changes. Each normal boot has one idle surface draw and at most two reusable surface buffers plus a small immutable cursor. Compiler roots are separate from runtime roots. Audits confirm that compilers, development tools, Xwayland and full desktop packages are absent from the images.

### Dependency cost

The stock Debian Weston dependency closure includes unused backend and multimedia libraries, including FreeRDP/FFmpeg and Mesa components. Those packages remain intact on disk. No remote-desktop, multimedia or audio server is started by this preview. A narrower upstream component build is a later footprint optimization. Occupied ext4 includes filesystem metadata; the 1536 MiB allocation is a development fixture size, not a minimum installation requirement.

M2 used a console device graph; M3 adds graphics and USB input. The difference above is an observed prototype comparison, not an isolated causal measurement of compositor overhead. Three boots give a range, not a confidence interval or tail-latency estimate.

## 3 Individual runs and verification

| Target | Run | Logout | Frame s | Idle MiB | After input MiB |
| --- | --- | --- | --- | --- | --- |
| x86-64 | 1 | pointer | 12.273 | 200.164 | 205.023 |
| x86-64 | 2 | escape | 12.621 | 190.586 | 200.340 |
| x86-64 | 3 | tab-enter | 12.624 | 195.355 | 199.918 |
| ARM64 | 1 | pointer | 16.147 | 141.223 | 145.777 |
| ARM64 | 2 | escape | 17.195 | 141.895 | 141.809 |
| ARM64 | 3 | tab-enter | 16.166 | 134.316 | 137.016 |

The largest within-phase RAM range was 0.43 MiB, below the preset 5 MiB gate. The largest post-input increase was 9.75 MiB, below the 16 MiB gate. Each phase also passed the 500 MiB RAM and 95 percent CPU-idle gates; readable-process PSS stayed below 250 MiB.

x86-64 median CPU idle plus I/O wait: 98.75 percent before input and 99.00 percent afterward; ARM64 median CPU idle plus I/O wait: 98.71 percent before input and 98.71 percent afterward.

### Failure containment

| Target | Injected failure | Verified result |
| --- | --- | --- |
| x86-64 | Compositor SIGKILL | Result signal; no client, compositor or socket remains |
| ARM64 | Compositor SIGKILL | Result signal; no client, compositor or socket remains |

A failed service result is expected in these two fault boots. Normal logout returns a successful inactive service. Automatic restart is disabled, preventing logout or failure from becoming an uncontrolled respawn loop. No authenticated relogin or restart UI is accepted in M3.

### Automated checks

Eight Rust tests, nine retained M2 analysis tests and 24 graphics analysis tests pass. The C++ client compiles for both targets with warnings treated as errors. Rust formatting and Clippy pass. The final evidence audit re-derives every record from its closed serial log, verifies all 12 scanout pixel hashes and rejects a modified RAM result and a corrupt PNG.

The six measured boots contain 126 delivered input actions. Images pass positive boot-time filesystem checks and read-only offline checks. Normal runs have no failed system units at the measured checkpoint. A successful short suite does not establish absence of all bugs or long-duration leak freedom.

## 4 Issues resolved

### Graphics and input initialization

Early ARM64 pilots found no DRM device, then no evdev input nodes. The drivers were present and manual loading created the devices. The QEMU profile now explicitly loads virtio_gpu, evdev and usbhid. Device ordering also needed custom udev systemd tags and stable aliases for the USB keyboard/tablet; ordinary DRM and input nodes were not exposed as the required device units by the default rules. Final boots verify this combined initialization path on both targets.

### Unnecessary activation redraw

A configure event that only changed activation state marked an unchanged surface dirty. The client now redraws for its initial configure or changed geometry. All accepted idle windows show exactly one surface draw. Input reuses at most two buffers; Tab focus can add one intentional redraw before Enter logout.

### Font cache permissions

The read-only system and protected home directory left Fontconfig without a writable cache. A private systemd-managed cache directory is now the only persistent writable cache location added for this session. The final cohort contains no Fontconfig cache errors.

### Build source consistency

Editing a long-running shell build through the shared directory produced a syntax error after an intermediate BUILD_OK message. That attempt is excluded. The frozen-build wrapper stages source/configuration/assets before execution. Both accepted images were freshly rebuilt through it and audited against the current production files. Read-only image inspection uses noload to avoid changing filesystem metadata or invalidating hashes.

### Evidence integrity

The parser removes journal console prefixes before validating full samples. Input completion uses an action counter, so permitted frame coalescing cannot falsely fail a fast input test. The runner stops QEMU before hashing its final serial stream, including any termination line. Fault validation permits only the expected Wayland disconnect after the explicit SIGKILL marker; other errors still fail.

Development failures and pilots remain in evidence/m3-development and are excluded from the accepted statistics. Build warnings about chroot service tooling and the builder keyring inference are retained; they are not described as runtime results. Final boot claims are grounded in the accepted logs and image audits.

## 5 Measurement and reproduction

After excluded warm-ups, the sequential suite alternates three measured boots per architecture. Each waits 60 seconds after readiness, takes three RAM/CPU snapshots five seconds apart, then scans PSS. After 21 input actions, a ten-second wait precedes three further snapshots. Before/after scanouts and logout complete each normal test.

Host: Apple M2 Max, 12 logical CPUs, 32 GiB RAM, QEMU 11.1.2. x86-64 uses q35/CPU max; ARM64 uses virt/cortex-a72. Both use TCG, two vCPUs, 1024 MiB, virtio GPU/block, USB keyboard/tablet and no network. Direct kernel/initramfs loading and snapshot disks are used. The builder was powered off before testing.

Checksum reads warm host caches before every boot. Other host workloads are uncontrolled; load averages are recorded. Host detection includes QEMU launch and 100 ms polling. Guest callbacks do not establish physical presentation, power-on latency, power consumption or battery life.

### Reproduction commands

Inside the disposable Linux builder, repeat these commands for arm64 and amd64. Use fresh output directories and export the five manifest payloads plus SHA256SUMS to build/m3-verified-ARCH.

```sh
sh scripts/run-frozen-build.sh compile ARCH
sh scripts/run-frozen-build.sh image ARCH /var/tmp/zuno-m3-final-ARCH
sh scripts/audit-graphics-image.sh ARCH
```

After verifying the exports and stopping the builder, run on the host with both QEMU targets and the Rust release verifier available. Use a new evidence directory.

```sh
cargo build --release --locked
mkdir evidence/m3-repeat
cp build/m3-verified-amd64/SHA256SUMS evidence/m3-repeat/amd64-image-SHA256SUMS
cp build/m3-verified-arm64/SHA256SUMS evidence/m3-repeat/arm64-image-SHA256SUMS
python3 scripts/run-graphics-suite.py evidence/m3-repeat
python3 scripts/audit_graphics.py evidence/m3-repeat --self-test
```

### Provenance and limits

Runner source commit: 5080feeb4bcdcfbdba69988fc93a9458fdd159d7. Evidence includes frozen input manifests, binary/source hashes, package inventories, logs, scanouts, JSON, CSV and the executed runner. Analysis tools are separate from image inputs. Image audits byte-compare the client, service, collector, module/udev policy and supplied branding with their sources.

Native x86-64/ARM64 parity is accepted only for the documented virtual devices. Physical hardware, acceleration, hotplug, multiple windows, accessibility, Qt, text entry/IME, clipboard, touch/rotation, suspend, authenticated login, Windows apps and real mobile devices remain later gates. The QEMU device policy is not a generic hardware policy.

Frozen inputs do not establish bit-for-bit image reproducibility. Exact tested package versions come from the archived Debian snapshot inventories.

[Running Weston](https://wayland.pages.freedesktop.org/weston/toc/running-weston.html)

[Weston kiosk shell](https://wayland.pages.freedesktop.org/weston/toc/kiosk-shell.html)

[Wayland core protocol](https://wayland.freedesktop.org/docs/html/apa.html)
