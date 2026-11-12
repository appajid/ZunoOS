# ZunoOS

Desktop-first platform on minimal Debian, with C++ and Rust first-party code,
x86-64 and ARM64 native targets, optional Windows compatibility, and a future
mobile device profile.

M0 through M3 pass for the documented QEMU fixtures, including the graphics preview on both architectures. This is **not a desktop OS release**.
See `docs/milestones.md` and `evidence/` for results. Historical M0–M1 records use the former working name NovaOS; current OS metadata and tooling use ZunoOS.

## Host tools

```sh
cargo test --locked
cargo run --locked -- doctor
cargo run --locked -- plan x86-64
cargo run --locked -- plan arm64
```

The Rust host tool has no third-party dependencies. It validates architecture
mapping, rejects unsupported targets, inventories tools, and verifies output
manifests. M3 adds a native C++ Wayland surface; application/service IPC remains M4 work.

## Linux image build

The host in this session is macOS ARM64. Debian root filesystems must be created
inside a disposable Linux VM. Do not install build dependencies on the user's
host OS. The pinned development VM is recorded in `config/builder.lock`.

Inside the Debian builder, install `mmdebstrap`, `ca-certificates`, `e2fsprogs`,
`qemu-user-static`, `binfmt-support` and `arch-test`. Confirm foreign architecture execution
before attempting amd64 on the ARM64 builder. Package inputs resolve through
the fixed Debian snapshot in `config/build.env`, with normal archive signature
and package hash verification enabled. Only the snapshot freshness expiry is
disabled, as required for a historical archive.

Use `docs/builder.md` for the verified QEMU fallback procedure and
`scripts/setup-builder.sh` for snapshot-based provisioning. The source archive
excludes multi-gigabyte raw images and compiler output; local boot artifacts
remain under the ignored `build/` directory.

```sh
sh scripts/build-rootfs.sh arm64 /var/tmp/zuno-arm64-run1
sh scripts/build-rootfs.sh amd64 /var/tmp/zuno-amd64-run1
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


## M2 measurement procedure

Build the release `zuno` tool, then run `python3 scripts/measure.py run --output
evidence/m2-repeat` with the two fixture directories `build/m2-arm64` and
`build/m2-amd64` available. Use a fresh evidence directory. The suite performs
one excluded warm-up and three measured boots per architecture, alternating
architectures sequentially. Each boot waits 60 seconds after readiness and
collects three memory samples. Raw disks and compiler output are excluded from
the source archive.

`scripts/update-probe.sh` supports an offline, verified probe-only update inside
the disposable Linux builder. Its allowed paths are deliberately restricted to
the two M2 build directories. All exported images must pass `zuno verify`.

Verified M2 results are in `docs/M2-report.md`; raw and derived evidence is in
`evidence/m2`. The rejected initial attempt remains under `evidence/m2-attempt1`.
The optional Word generator `scripts/write_m2_docx.py` requires python-docx; the
measurement and Markdown-analysis tools use only the Python standard library.

## M3 graphics preview

The preview uses Weston DRM/KMS with Pixman and a first-party C++20 surface.
It redraws on changes, supports keyboard/pointer controls and clean logout,
and runs as a locked non-root user. The supplied symbol and original SVGs are
included. This is one preview surface, not a multi-application desktop shell.

Use `scripts/run-frozen-build.sh compile ARCH` and then
`scripts/run-frozen-build.sh image ARCH /var/tmp/zuno-m3-final-ARCH` inside the
Linux builder. ARCH is arm64 or amd64. Compiler roots stay outside runtime roots.
See `docs/builder.md` for export and read-only audit instructions.

With final fixtures in `build/m3-verified-arm64` and `build/m3-verified-amd64`,
stop the builder, prepare the image manifests in a new evidence directory, then:

```sh
python3 scripts/run-graphics-suite.py evidence/m3-repeat
python3 scripts/audit_graphics.py evidence/m3-repeat --self-test
```

M3 verifies six measured boots, 36 normal RAM snapshots, 126 input actions,
12 scanouts, three logout methods per architecture and two forced compositor
failure cleanups. Two warm-ups and all development pilots are excluded from the
headline statistics. `docs/M3-report.md` contains the verified results and limits;
`evidence/m3` contains raw data. The optional Word export requires python-docx.
Physical devices, accelerated rendering, authenticated login, Windows apps and
mobile behavior remain unverified. The QEMU-specific device policy is explicit
in `config/graphics` and is not a generic hardware-support claim.

## M4 native app and IPC

The C++20 Settings app communicates asynchronously with a separate Rust service
over the versioned system D-Bus interface `org.zunoos.Platform1`. Both processes
run under locked non-root accounts. The service has no external Rust crates;
both reuse runtime libraries already present in M3. The preference is ephemeral
and demonstrates acknowledged writes, revision checks and restart recovery.

Inside the disposable Linux builder, use `scripts/build-m4.sh compile ARCH`,
`scripts/build-m4.sh image ARCH /var/tmp/zuno-m4-final-ARCH`, and
`scripts/audit-m4-image.sh ARCH /var/tmp/zuno-m4-final-ARCH`. Export fixtures as
`build/m4-verified-ARCH` following `docs/builder.md`, then stop the builder.
On the host, run the suite and independent audit against a new evidence folder:

```sh
python3 scripts/run-native-suite.py evidence/m4-repeat
python3 scripts/audit_native.py evidence/m4-repeat --self-test
```

`docs/M4-design.md` defines the protocol and gates. `docs/M4-report.md` records
verified results; `evidence/m4` contains the acceptance cohort. The verification
collector requires `zuno.m4=verify` and disables itself on ordinary boots.
Broker reconnection, durable settings, system-wide preference effects, physical
devices, mobile behavior and Windows applications remain later work.

## M5 application contract

A strict manifest installs the C++ sample at a fixed versioned path. The Rust
runtime verifies its digest and manages launch/stop/restore through fixed systemd
units. A separate trusted picker approves one curated read-only document; the
broker transfers a descriptor after kernel peer-identity checks. The app cannot
open the protected document directory by path. Private state preserves an open
counter, while document approvals and descriptors require fresh user action.

Build with `scripts/build-m5.sh compile ARCH` and
`scripts/build-m5.sh image ARCH /var/tmp/zuno-m5-final-ARCH` in the disposable
Linux builder, then run `scripts/audit-m5-image.sh` as documented in
`docs/builder.md`. Export both fixtures to `build/m5-verified-ARCH` and stop the
builder before the host suite:

```sh
python3 scripts/run-application-suite.py evidence/m5-repeat
python3 scripts/audit_application.py evidence/m5-repeat --self-test
```

See `docs/M5-design.md` for the schema, budgets, trust boundaries and limits, and
`docs/M5-report.md` for verified results. The collector requires `zuno.m5=verify`.
This is one application and one curated file, with a trusted root broker and
trusted desktop/picker identity. General app packaging, arbitrary file browsing,
comprehensive sandboxing, Windows apps and physical/mobile devices remain later
work. The Rust runtime has no external crates and adds no Debian runtime package.

## M6 native desktop increment

A first-party C++ launcher/background client now uses Weston's desktop-shell
module. Settings opens through the Rust lifecycle broker. Native controls support
maximize/restore, minimize/switch, title-bar move, resize and close. Tab and Enter
operate the launcher; F10, Space, M, explicit Alt/Tab selection and Escape support
the tested keyboard workflow. Closing Settings leaves the desktop running.

```sh
python3 scripts/run-desktop-suite.py evidence/m6-repeat
python3 scripts/run-window-buttons-suite.py evidence/m6-repeat
python3 scripts/audit_desktop.py evidence/m6-repeat --self-test
```

Prepare both build/m6-verified-ARCH fixtures following docs/builder.md and stop
the builder first. docs/M6-design.md defines the scope and gates; docs/M6-report.md
contains verified results and the historical M3 comparison. The implementation
adds no Debian runtime packages or third-party Rust crates. It remains a
single-app, single-output prototype, with Settings restarted on launcher open.
General app discovery/activation, taskbar, authenticated login/locking,
accessibility, mobile/physical hardware and Windows compatibility are later work.

## M7 optional Windows application proof

The separate x86-64 Wine profile verifies 7-Zip 26.06 x64 installation, visible
Windows File Manager, GUI ZIP save/reopen, independently checked contents and
vendor uninstall. No Windows app is added to the native launcher yet. It is an
opt-in test unit, not general Windows compatibility. See docs/M7-report.md,
docs/M7-design.md and docs/builder.md. The original 128 MiB aggregate Wine PSS
target is unmet and remains open; the runtime/prefix costs are published rather
than added silently to the M6 baseline. ARM64 Windows support is not claimed.
