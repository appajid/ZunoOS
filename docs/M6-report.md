# ZunoOS M6 Desktop Shell Verification

Native launcher window controls and Settings entry point

12 November 2026 | Verified QEMU prototype results

M6 passes on x86-64 and ARM64. A first-party C++ launcher opens the installed Settings app through the Rust runtime. Native window controls maximize, restore, minimize, move, resize and close real Wayland windows. Six measured boots repeat a keyboard-driven workflow, verify permissions and saved-state relaunch, and finish with a live launcher and services.

### Median results

| Metric | x86-64 | ARM64 |
| --- | --- | --- |
| Launcher idle OS RAM MiB | 209.03 | 145.84 |
| RAM with Settings open MiB | 218.68 | 157.92 |
| RAM after Settings relaunch MiB | 220.28 | 151.23 |
| Launcher warm PSS MiB | 7.246 | 7.127 |
| Rust broker warm PSS MiB | 0.639 | 0.537 |
| First launcher frame seconds | 13.59 | 17.44 |

Three measured boots per architecture; each RAM phase is the median of three samples. RAM is (MemTotal minus MemAvailable) / 1024. PSS is proportional process memory and overlaps whole-system accounting. First frame is a guest Wayland callback under CPU emulation, not physical presentation or firmware-to-desktop latency.

### Accepted scope

The measured cohort contains 54 RAM snapshots, 54 scanouts, 12 acknowledged preference writes, six file reads, eighteen protected-path denials, 36 launcher API denials and twelve privileged-shell-role denials. Each boot verifies same-process minimize/restore, a real window move and resize, and a new Settings process on relaunch. Two ordinary workflow boots, two excluded warm-ups and two extra pointer-button boots are separate from these RAM statistics.

This is a single-app desktop-shell increment. A complete desktop, general app store, comprehensive sandbox, authenticated login, physical/mobile devices and Windows/Mac compatibility remain later gates.

## 1 The native launcher

![ARM64 measured run 1 showing the first party launcher over a static desktop background](../evidence/m6/arm64-run1-launcher.png)

The C++ shell client supplies the background and a normal launcher window. Settings and Close Settings are selected with Tab and Enter/Space or pointer. Escape leaves the launcher running. No browser, full desktop toolkit or new Debian runtime package is added.

### Keyboard workflow

Enter opens Settings. F10 maximizes; Space changes the preference after the service acknowledges it. F10 restores normal geometry and M minimizes. In this two-window profile, hold Alt, tap Tab twice and release Alt to select Settings again. The same explicit switcher cycle restores focus after closing the picker or Settings. The scripted workflow verifies focus events and PID continuity.

The launcher sends bounded asynchronous version 1 requests to the Rust broker. Opening Settings restarts the installed sample to bring it forward. Its private open counter survives, while document approval requires fresh user action. This is a single-app entry point, not a general running-window activation API or complete taskbar.

## 2 Verified window controls

![ARM64 measured run 1 after title bar move and bottom right resize](../evidence/m6/arm64-run1-resized.png)

| Control | Verified behavior |
| --- | --- |
| F10 and maximize button | Compositor acknowledges maximize and normal geometry restore |
| M and Alt Tab switcher | Window hides and the same Settings process returns |
| Title bar and resize grip | Scanout position changes and compositor reports new dimensions |
| Escape and close button | Settings exits cleanly and the launcher remains alive |

The normal Settings window is 800 by 680. Maximize uses 1024 by 768. Normal geometry is remembered before maximize, including the zero-suggested-size restore case in the implementation. Actual move and resize evidence is re-derived from scanout pixels and compositor configure events. Resizing retires released buffers and enforces minimum/maximum allocation bounds.

Weston desktop-shell replaces kiosk-shell, using Pixman, one workspace and disabled animations. The first-party client binds the private desktop-shell protocol only on the connection Weston created for it. Separate app and desktop-UID connections are denied. The protocol and upstream license are retained in the source archive.

## 3 Footprint and M3 comparison

| Metric | x86-64 | ARM64 |
| --- | --- | --- |
| Occupied ext4 MiB | 930.75 | 946.79 |
| Allocated image MiB | 1536 | 1536 |
| Debian runtime packages | 321 | 318 |
| C++ combined executable KiB | 67.52 | 67.40 |
| Rust runtime and broker KiB | 418.43 | 386.27 |
| M3 initial RAM MiB | 195.36 | 141.22 |
| M6 minus M3 initial RAM MiB | +13.67 | +4.62 |

Runtime package names and exact versions match M5. The C++ executable serves launcher, Settings and picker roles; unused platform IPC is disabled in launcher/picker roles. The Rust runtime has no third-party crates. Compiler roots, SDKs and raw images are excluded from the source download. The offline ext4 figure precedes first-boot app installation; the 1536 MiB allocation is a fixture size.

### Resource gates

All measured windows stay below 500 MiB, with warm/recovery growth below 32 MiB. The largest within-window RAM range is 0.20 MiB, below 5 MiB. The lowest idle plus I/O-wait CPU fraction is 98.26 percent, above 95 percent. Each sampled first-party process and compositor has one thread. Launcher/app PSS stays below 32 MiB and broker PSS below 8 MiB. Window buffers remain within four generations, plus one fixed background buffer.

### Interpretation

M3 contains one fullscreen graphics-preview surface. M6 initial samples contain a background, launcher and platform/broker services; warm and recovery samples also contain Settings. These are separate cohorts and workloads on the same virtual-device profile. The delta is an observed comparison, not an isolated causal estimate of shell overhead or a guaranteed saving.

MemAvailable estimates reclaimable availability, while PSS apportions shared pages. Small collectors are included in RAM windows; PSS scans, input, moves/resizes and lifecycle transitions stay outside them. Picker/switcher peak RAM is not measured. Cache state, host activity and emulator scheduling affect results. Three boots give observed ranges, not confidence intervals or long-duration leak proof.

## 4 Individual runs tests and fixes

| Target | Run | Idle MiB | Warm MiB | Relaunch MiB | Frame sec |
| --- | --- | --- | --- | --- | --- |
| x86-64 | 1 | 209.03 | 218.68 | 220.28 | 14.23 |
| x86-64 | 2 | 202.68 | 211.83 | 214.39 | 13.49 |
| x86-64 | 3 | 215.20 | 229.51 | 222.70 | 13.59 |
| ARM64 | 1 | 137.50 | 148.59 | 151.23 | 18.30 |
| ARM64 | 2 | 153.18 | 159.79 | 156.04 | 17.44 |
| ARM64 | 3 | 145.84 | 157.92 | 150.22 | 17.29 |

### Permissions and state

Each full boot denies LAUNCH/STOP from app UID 993 and unrelated UID 994, rejects unsupported versions from trusted UID 996, and rejects privileged shell-role binding from both app and separate desktop-UID connections. The trusted root broker accepts fixed lifecycle actions only. The app remains unprivileged, with M5 document namespace/UID controls. This is not comprehensive hostile-application or Wayland isolation.

M4 protocol/permission diagnostics, including 1000 GetState calls, run before idle samples. GUI writes advance the same service epoch from revision 2 to 3 and then 4 across app relaunch; an independent final CLI read agrees. The app reads the approved file through a read-only descriptor, cannot open protected paths, closes the descriptor, and restores its private counter in a new process.

### Tests and audit

Fifteen Rust runtime tests and five platform model tests pass on each Linux target. Eight host, nine M2, 24 M3, 26 M4, 30 M5 and 32 M6 evidence tests pass: 149 distinct cases. C++ warnings are errors. Rust formatting and Clippy pass. The independent audit re-parses closed logs, verifies source/image/log/pixel hashes and re-derives move/resize geometry. Negative controls reject altered RAM and a corrupt scanout. Two additional ordinary boots verify pointer maximize, restore, minimize and close hit regions on both targets; their ten scanouts are independently checked and excluded from RAM statistics. The extracted download is audited again.

### Corrections before acceptance

Launcher/picker IPC was disabled with null-safe descriptor access. Normal geometry is retained across maximize/restore, and file selection expiry is checked independently of listener readiness. The first acceptance attempt exposed an intermittently failing stock on-screen keyboard helper; it is explicitly disabled because text input/IME is outside M6. Audit and harness checks reject any helper startup. Launcher status text also distinguishes opening and closing. Pilot harness assumptions about automatic focus were replaced with explicit keyboard switching, and a resize matcher was corrected to include timestamps. Visual report QA then caught footer/card overlap in a smaller window and a fixed picker width; both were corrected and resize tests now exercise the 640 by 600 minimum. That stricter test also exposed a compositor suggestion below the declared minimum; the client now enforces its content minimum instead of exiting. The pre-layout cohort is retained separately. Passing pilots are excluded; final images are rebuilt from frozen inputs. The prototype does not establish absence of all bugs.

## 5 Reproduction and remaining scope

Both targets use QEMU 11.1.2 TCG, two vCPUs, 1024 MiB, 1024 by 768, virtio GPU/block, USB keyboard/tablet, no guest network and direct kernel/initramfs boot. x86-64 uses q35/CPU max; ARM64 uses virt/cortex-a72. Host: Apple M2 Max, 12 logical CPUs and 32 GiB RAM. Snapshot disks preserve golden images.

The builder is powered off before the sequential cohort. Each target has an ordinary workflow boot without test injection and one full excluded warm-up. Three measured boots per target alternate architectures. Initial samples follow a 60-second wait; warm and recovery phases follow ten-second waits. Each phase has three samples five seconds apart. Checksum reads warm host caches; other host activity is uncontrolled and load averages are recorded.

### Build and verify

In a disposable Linux builder, replace ARCH with arm64 or amd64. Use fresh image paths and follow docs/builder.md to export both fixtures and sidecars.

```sh
sh scripts/build-m6.sh compile ARCH
sh scripts/build-m6.sh image ARCH /var/tmp/zuno-m6-final-ARCH
sh scripts/audit-m6-image.sh ARCH /var/tmp/zuno-m6-final-ARCH
```

With build/m6-verified-ARCH fixtures on the host and the builder stopped:

```sh
cargo build --release --locked
python3 scripts/run-desktop-suite.py evidence/m6-repeat
python3 scripts/run-window-buttons-suite.py evidence/m6-repeat
python3 scripts/audit_desktop.py evidence/m6-repeat --self-test
```

### Provenance

Verification production commit: 880ffbfcd33afb312fc204eb28b9190ea3cdcd3a. The archive contains implementation, protocol/license, immutable input fingerprints, binary/package inventories, build/test logs, serial traces, scanouts, JSON and CSV. Read-only audits check native ELF targets, accounts, policy, dependencies, branding and ext4 occupancy. Post-suite checks verify unchanged golden images. Frozen inputs do not establish bit-for-bit image reproducibility.

### Remaining work

General application discovery, activation/taskbar APIs, authenticated login/locking, multiple outputs, accessibility, text input/IME, touch/rotation, shell/broker crash UX, durable system preferences, signed upgrades, physical acceleration/mobile hardware and Windows/Mac compatibility remain later gates. The Settings preference is ephemeral and has no system-wide animation effect. No desktop release date is committed.

[Weston desktop shell protocol source](https://sources.debian.org/src/weston/14.0.2-1/protocol/weston-desktop-shell.xml/)
