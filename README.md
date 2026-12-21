# ZunoOS

**Current engineering checkpoint: C1.** Integrated updater trust with isolated test
keys is verified on x86-64 and ARM64 QEMU. Ordinary private provisioning and
separate update/refusal/fallback/retry checks passed. See [C1 results](docs/C1-results.txt)
and the [readiness checklist](docs/Release-Readiness-Checklist.txt).
Alpha/Beta remain open; C2 independent install/rescue and C3 boot-state recovery
are next. Physical ARM64/current ThinkPad testing pending; USB unchanged.

Desktop-first platform on minimal Debian, with C++ and Rust first-party code,
x86-64 and ARM64 native targets, optional Windows compatibility, and a future
mobile device profile.

M0–M6 pass for their documented QEMU scopes; M7 verifies a curated Windows app with a memory-budget limitation. M8 has partial ThinkPad hardware verification. M9 verifies a signed A/B recovery prototype in x86-64 and ARM64 QEMU. M10.1–M10.10 now verify the native desktop prototype, bounded notifications, session locking, compose/scaling, native accessibility and six signed integration scenarios on both QEMU targets. Physical ARM64 and production release qualification remain pending. This is **not a desktop OS release**.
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
manifests. The native desktop uses C++ Wayland surfaces and Rust platform services with typed IPC.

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

M1 loads its kernel/initramfs directly. M9 additionally boots real GRUB via x86-64 BIOS and ARM64 EFI, and verifies signed A/B update recovery on disposable storage. Installer, encryption and Secure Boot remain separate gates.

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

## Desktop preview expansion

The next preview adds a native workspace, dock navigation, small private file
browser, network/audio/power controls and an on-demand Rust controls broker.
The optional x86-64 image exposes the tested 7-Zip lifecycle; ARM64 reports the
compatibility limit. Both architecture workflows pass in QEMU. ThinkPad logs
verify basic display/input, Wi-Fi transfer, audible stereo and Fn+F10 maximize.
Five physical S3/Wi-Fi cycles passed post-wake DNS/digest checks; broader
post-wake input/audio, file/Ethernet and final resource
measurements, Ethernet and physical ARM64 remain pending. Bounded Wi-Fi recovery
passes virtual-radio tests; its physical Intel driver retest remains open.

See [verification](docs/Desktop-Preview-Verification.txt) and the
[remaining ThinkPad tests](docs/ThinkPad-Final-Test-Guide.txt). See also the
[latest Wi-Fi findings](docs/ThinkPad-Round6-Findings.txt).

## M9 update and recovery prototype

See [M9 report](docs/M9-report.md), [design](docs/M9-design.md) and
[reproduction](docs/M9-reproduction.md). Twelve QEMU scenarios pass independent
disk audits across x86-64 and ARM64. Physical ARM64 remains pending; M9 does
not rewrite the ThinkPad USB or establish a production update trust chain.

## M10 desktop workflows

M10's bounded QEMU desktop prototype is complete, including authenticated lock,
notifications, input/accessibility/scaling and signed-slot integration. See
[M10 closure](docs/M10-closure.md) and [M10 report](docs/M10-report.md) for the
qualified scope. Physical ARM64 remains pending.

## Local build storage

Large build/cache/scratch files use Macintosh HD2. The compacted active compiler
VM, source and reports stay on the internal SSD; private development keys stay outside the repository on the internal
disk. Use [the storage guide](docs/storage.md) and
`python3 scripts/start-storage-builder.py --check-storage` before builds.
Keep the volume connected while building or running its VMs.

M11: bounded native Windows editor qualification completed on both QEMU targets. See docs/M11-results.txt; physical ARM64 pending and x64-on-ARM translation unsupported.


## M12 encrypted installation prototype

Linux 7.3.4 native-only x86-64/ARM64 QEMU qualification passed: guarded Rust
regular-file installation, encrypted user state, recovery, PAM unlock, signed
update/fallback, interruption at the unlock prompt and modified-signature denial.
This is not a physical installer or production OS release. Existing M11 Windows
profiles and the ThinkPad USB are separate and have not been upgraded by M12.
Physical ARM64 remains pending. See [verified report](docs/M12-results.txt) and
[reproduction/evidence map](docs/M12-reproduction.txt).


## M13 reliability and budgets

Bounded x86-64/ARM64 QEMU qualification passed: 30-minute soaks, three firmware
boots per target, memory pressure/contained OOM, service recovery and independent
file/Trash/disk audits. Three real x86 virtual sleep/wake cycles passed after
signed graphics and QEMU power-controller fixes. Late RAM: 218.31 MiB
x86-64 / 157.84 MiB ARM64, using the qualified allocator/log policies.
These are virtual engineering profiles, not a production release. Physical
ARM64 and physical M13 ThinkPad checks remain pending; USB unchanged.
See [verified report](docs/M13-results.txt), [reproduction](docs/M13-reproduction.txt)
and [maintenance boundaries](docs/M13-security-ownership.txt).


## M14.1 normal system image integration

Normal-slot driver/resource integration and twelve QEMU workflows passed on
x86-64 and ARM64. M13 fixes now travel with each slot and signed updates, with
installed-root driver reload verified. A versioned Rust updater fixes false boot
fallback by using RAUC's typed Mark reply without full status enumeration; the
original health signals and deadlines remain. Three Rust tests and 4 KiB ELF
checks pass per ABI. Median idle RAM: 216.41 MiB x86-64 /
155.54 MiB ARM64. M14 release review remains open; these are
native-only development-trust QA candidates. Physical ARM64 and current ThinkPad
testing remain pending; USB unchanged. See [verified report](docs/M14.1-results.txt),
[release review](docs/M14-release-review.txt) and
[recovery guide](docs/M14-QEMU-Recovery-Guide.txt).


## M14.2 safe slow-update lifecycle

Sixteen QEMU workflows passed across x86-64 and ARM64, including real installer
stall, safe pending status, worker interruption/retry and stale-receipt checks.
[Verified report](docs/M14.2-results.txt). Development profiles; production and
physical ARM64 remain pending.


## M14.3 private desktop runtimes

Ten QEMU workflows passed across x86-64 and ARM64: private runtime permissions,
Settings/file-grant GUI, restart/recovery, signed updates and fallback.
No new idle daemon; inherited production native binaries remain unchanged.
[Verified report](docs/M14.3-results.txt). Physical ARM64 and production release
remain pending; USB unchanged.


## M14.4 compositor lifecycle cleanup

Ten QEMU workflows passed across x86-64 and ARM64. Close-fade resources are
cleaned before layer teardown; active, minimized, near-close and locked restarts
work without the inherited finalization warning. No new background daemon.
[Verified report](docs/M14.4-results.txt). Physical ARM64 and production release
remain pending; USB unchanged.


## M14.5 session runtime lifecycle

Disposable server/app runtime cleanup and protected lock state are qualified
in bounded x86-64/ARM64 QEMU workflows, without a new resident daemon.
[Verified report](docs/M14.5-results.txt). Physical ARM64 and production release
remain pending; USB unchanged.


## M14.6 desktop bus policy

Explicit app bus permissions and retained notification owner operations are
qualified in bounded x86-64/ARM64 QEMU workflows, preserving M14.5 lifecycle
checks and resource gates. [Verified report](docs/M14.6-results.txt). Physical
ARM64 and production release remain pending; USB unchanged.


## M14.7 automated QA separation

Ordinary desktop boots no longer require test observers or a host test share.
Separate diagnostic boots retain bounded x86-64/ARM64 regressions.
[Verified report](docs/M14.7-results.txt). Physical ARM64 and production release
remain pending; USB unchanged.


## M14.8 System details

Home/F12 opens native System details with on-demand memory and update-request
snapshots. Both architectures verified in QEMU, within fixed footprint budgets.
[Verified report](docs/M14.8-results.txt). Physical ARM64 and production release
remain pending.


## M14.9 ordinary candidate boot and persistence

Unchanged native payloads pass ordinary slot-B/recovery and failed-B-to-A
fallback with real rebooted file-persistence chains in QEMU on both architectures.
[Verified report](docs/M14.9-results.txt). Physical ARM64 and production release
remain pending; A-side installation was staged during prior diagnostic tests.


## M14.10 private System reports

Save a private System snapshot from the native desktop. Export/reopen/cold
persistence and existing regressions verified on both QEMU architectures.
[Verified report](docs/M14.10-results.txt). Physical ARM64 and production release
remain pending.


A2.2 bounded desktop login/logout checkpoint — 20 November 2026
Verified six complete QEMU workflows across x86-64/ARM64, including ordinary
login/logout/cold persistence and negative/recovery/cleanup checks. Current
product masters: HD2 build/a22-r8-{arm64,amd64}; native R12. Accepted case disks
are normal.img (ordinary + cold) and diagnostic-r3.img (final tools-v10).
Root/source/unit/ELF/data/identity/GPT/LUKS/resource/visual audits and full immutable
master readbacks passed. Canonical acceptance evidence/a2.2-r10/verified-results.json;
ordinary evidence a2.2-r8, final diagnostic/audits a2.2-r10. Preserve ALL prior
a22/a2.2 pilots, backings and original identities; earlier pending paragraphs are
historical, not acceptance of those partial runs. In particular diagnostic.img
and diagnostic-r2.img are unaccepted or unused cases, never substitutes for r3.
The machine platform service may restart at sign-in; OLD PID/epoch cleanup and
stale mutation refusal are verified. One small connection-owned PAM process stays
while signed in; no new poller/package/framework. See docs/A2.2-results.txt and
A2.2-session-contract.txt for measured limits, fade-role/shutdown fixes and native
scope. Full A2/Alpha/Beta remain OPEN; A2.3 broader lifecycle qualification and
A2.4 user-created credentials follow. Physical ARM64/current ThinkPad pending;
USB unchanged. Local source/evidence/report publication is HD2/releases/A2.2,
with a separate publication receipt. Do not publish private development keys.


A2.3 session lifecycle qualification — 20 November 2026
Six fresh ordinary/cold/diagnostic QEMU workflows passed on x86-64 and ARM64,
including three additional complete ordinary session cycles per ABI, failure
recovery and stale connection/generation refusal. Six read-only stopped-state
checks and four full Root A payload readbacks passed. Accepted A2.2 R8 shipping
payload unchanged; A2.3 adds zero image bytes/packages/daemons. New frozen cases:
HD2 build/a23-r1-{arm64,amd64}/normal.img and diagnostic.img. Canonical acceptance:
evidence/a2.3-r1/verified-results.json; report docs/A2.3-results.txt. Preserve all
cases and startup-pilot records. A2.4 user-created credentials/provisioning is
next; full A2/accounts gate and Alpha/Beta admission stay OPEN. Physical ARM64
and current-build ThinkPad remain pending; USB unchanged. Local report/source/
evidence publication is HD2/releases/A2.3 with a separate readback receipt.


A2.4 bounded single-account console provisioning — 20 November 2026
Verified C++ hidden/confirmed credential setup and Rust independent password
policy on both native ABIs, two fresh encrypted QEMU installations and four
ordinary/cold desktop workflows. New disk/recovery/PAM keys work; old shared
keys/password refuse. Four read-only state/fsck audits and four complete Root A
readbacks/GPT identity checks pass. Desktop root unchanged; no new resident
service/package. Final cases are HD2 build/a24-r3-{arm64,amd64}/installed.img and
normal.img, frozen 0444. Native binaries/sources are qualified R2 builds; R2 disk
profiles remain REJECTED. R1 signal cancellation and R2 missing internal health
metadata were fixed; retain every failed pilot/partial output and original path.
Canonical evidence/a2.4-r3/verified-results.json; report docs/A2.4-results.txt.
Private per-run QA credentials and header backups are excluded from archives.
Local report/source/evidence publication: HD2/releases/A2.4, separate readback
receipt. This is console setup for a fixed internal account, not a graphical
wizard, multiuser manager, physical installer or release admission. Reconcile
current-candidate sleep/authorization and candidate-wide gates before closing
full A2/accounts readiness; production trust and other Alpha/Beta gates remain
OPEN. Physical ARM64/current-build ThinkPad pending; physical USB unchanged.


A3.1 encrypted-image recovery checkpoint — 20 November 2026
Verified eight bounded QEMU workflows across x86-64/ARM64: wrong-key and complete
header/keyslot-loss refusal, matching-backup restoration boot and disk-key cold
boot. Four read-only decrypted-state audits, two headerless/boot-filesystem
checks, six Root A readbacks/GPT checks and exact ciphertext preservation before
boot pass. No new product binaries/packages/services; normal root growth zero.
Final positives: build/a31-r1-arm64/recovered.img and build/a31-r2-amd64/recovered.img.
Negative cases remain build/a31-r1-{arm64,amd64}/wrong-keys.img and damaged.img,
all frozen 0444. R1 x86 recovered.img is an UNCLEAN/INCOMPLETE GUI pilot, not a
runtime pass: first Files dock click lacked acknowledgement; ACPI fallback did
not stop it, QEMU SIGTERM was used. Preserve that pilot and all original paths.
R2 x86 was freshly restored again and passed existing keyboard controls with
Home-paint/fade readiness. No OS pointer fix or pointer reliability is claimed;
the cold-input observation/root cause remains open. Recovery tooling ran in the
retained ARM64 Linux compiler, and both target OS architectures booted in QEMU;
no standalone x86/physical recovery environment is qualified. Canonical evidence:
evidence/a3.1-r1/verified-results.json, with explicit R2 positive references.
Report/guide/source/evidence publication: HD2/releases/A3.1 with separate member
readback receipt; private header backups/credentials/keys omitted. Sources and
backups unchanged; physical USB untouched. Next A3.2 installer packaging and
interruption/recovery matrix, then trust/custody increments. A2 sleep/authorization,
input reliability, production trust and Alpha/Beta admission remain OPEN.
Physical ARM64/current-build ThinkPad pending. Do not overwrite accepted fixtures.


A3.2 bounded installer packaging/atomic publication — 20 November 2026
Verified eight QEMU workflows across x86-64/ARM64: late prepublication stop,
artifact-preserving refusal/fresh retry and ordinary/cold keyboard desktop boots.
Earlier two checkpoints per ABI are paused snapshots, not actual power cuts.
C++ preflight refuses partial/header conflicts; Rust writes private .partial and
exclusively publishes the held inode after clean finalization. No desktop root
change or new resident service. Ten native Rust tests/ABI, HD2 publication probes,
terminal/package negatives, stopped-state/fsck/key/header audits, Root A/GPT and
full immutable artifact readbacks pass. Final profiles: HD2 build/a32-r2-*;
canonical evidence/a3.2-r2/verified-results.json. Preserve all partials, snapshots,
failed R1 c_char build, auditor probe and compiler terminal-recovery evidence.
The idle compiler terminal pilot was SIGTERM-stopped before audits, journal replayed;
final root check ran mounted read-only and final container check stopped/clean.
Tools packages remain unsigned engineering inventories; private credentials,
headers and keys excluded from HD2/releases/A3.2 source/evidence publication.
Full A3 remains OPEN: next expand the interruption/update/rollback matrix, then
separately scope A3.3 trust/custody. A2 sleep/authorization and pointer/input gates,
physical ARM64/current ThinkPad and Alpha/Beta admission remain OPEN. USB unchanged.
See docs/A3.2-results.txt and A3.2-remaining-matrix.txt; no hardware power-loss claim.


A3.2-space low-space / copying ENOSPC checkpoint — 20 November 2026
Verified bounded failure/refusal/fresh retry and ordinary/cold desktop tests on
x86-64/ARM64 QEMU. C++ space refusal now precedes password prompts; independent
Rust space refusal precedes source hashing and secret consumption. A real capped
ext4 target returned kernel ENOSPC during copying after simulated competing
allocation. No final/header was published, private partial was preserved and
same-name reuse refused; fresh retries with ordinary tools succeeded. Principal
images/state/key/header/fsck/Root A/GPT/readback audits pass. Desktop root unchanged,
no new resident service; frontend grows 4 KiB per ABI, backend file sizes unchanged.
HD2 profiles build/a32space-r1-*; evidence/a3.2-space-r1/verified-results.json;
local report/tools/source/evidence releases/A3.2-space. Preserve all fixtures and
older A3.2 identities. QA hooks stay out of packages/normal root; private credentials,
headers and keys excluded. This tests exhaustion, not power cuts. Full A3 remains
open: actual copy cuts, key/header/state/post-link errors, update/rollback and trust
need further increments. A2 input/sleep/authorization, physical ARM64/current
ThinkPad and Alpha/Beta admission remain open. USB unchanged.


A3.2-copy controlled mid-copy VM stop — 21 November 2026
Verified eight QEMU workflows on x86-64/ARM64: actual guest stop after 16 MiB
real writes to a partial image, same-name refusal/fresh retry and ordinary/cold
keyboard desktop boots. Final/header/complete receipt absent at cut; full partial
SHA preserved through retry/readback. Four read-only state/fsck/key/header audits,
partial-prefix/privacy audits and four Root A/GPT checks pass. Exact A3.2-space
product tools/packages reused; no product/root/service growth. QA-only gate is
absent from fresh retry/normal root/packages. No physical cache power-loss claim.
New HD2 profiles build/a32copy-r1-*; evidence/a3.2-copy-r1/verified-results.json;
report/source/evidence releases/A3.2-copy. Preserve cut stages (may be unclean),
partials and all previous identities. Private credentials/headers/keys excluded.
Other encryption/key/header/state/post-link failures, update/rollback, production
trust, A2 input/sleep, physical ARM64/current ThinkPad and Alpha/Beta remain open.
USB unchanged. See A3.2-copy-results.txt for bounded scope.


A3.2-crypt key/header command-failure checkpoint — 21 November 2026
Verified ten QEMU workflows across x86-64/ARM64: injected recovery-key-add and
header-backup command failures, fresh retry and ordinary/cold keyboard desktops.
Failure cleanup/refusal, private partial preservation, no final/header and exact
retained hashes pass. Independent failure-state audits show disk-only/unformatted
state for failed key addition and two-key/clean prepared state/no completion for
failed header backup. Successful key/header/state/fsck/identity/data audits, eight
Root A/GPT checks and eight principal-file readbacks pass. Product binaries/root/
services unchanged; native/package qualifications inherited, no new runs claimed.
New HD2 profiles build/a32crypt-r1-*; evidence/a3.2-crypt-r1/verified-results.json;
local report/source/evidence releases/A3.2-crypt. Preserve all prior identities and
new partials. QA wrappers absent from retry/normal root/packages. Private QA
credentials, headers and signing keys excluded. These are pre-command nonzero
exits, not actual storage faults or cuts. Encrypted-state power cuts, mid-write/
cleanup/post-link failures, update/rollback, trust, A2 input/sleep, physical ARM64/
current ThinkPad and Alpha/Beta admission remain open. USB unchanged.


A3.2-statecut mounted encrypted-state guest stop — 21 November 2026
Verified eight QEMU workflows across x86-64/ARM64: controlled guest stop after
real password tool returns with encrypted state mounted, same-name refusal/fresh
retry and ordinary/cold keyboard desktops. Original partial hashes unchanged;
final/header/completion absent at cut. Only fresh analysis copies undergo normal
ext4 mount/journal replay, with clean post-unmount fsck/no recovery flag and no
generic repair command. Observed flags/transitional files recorded in report.
Four successful-state/key/header/fsck audits, eight Root A/GPT checks and eight
file readbacks pass. Exact qualified product tools/root/packages unchanged;
native/package qualifications inherited. Cut/analysis fixtures are not boot or
resume candidates. No physical cache power-loss or all-timing guarantee.
HD2 build/a32state-r1-*; evidence/a3.2-statecut-r1/verified-results.json; local
report/source/evidence releases/A3.2-statecut. Preserve original partials, clones
and all older identities; private QA values/headers/keys excluded. Other key/
header/backup/cleanup/post-link errors, update/rollback, trust, A2 input/sleep,
physical ARM64/current ThinkPad and Alpha/Beta remain open. USB unchanged.


A3.2-publish post-link directory-sync error checkpoint — 22 November 2026
Verified eight QEMU workflows across x86-64/ARM64: injected post-link directory
fsync EIO, same-name refusal/fresh retry and ordinary/cold keyboard desktops.
Error retains final+partial as two names for one inode and matching private
backup, with internal completion marker but no command success receipt. Original
ambiguous image remains unbooted; full hashes unchanged. Six read-only state/key/
header/fsck audits, six Root A/GPT checks and six distinct image readbacks pass.
Qualified product binaries/packages/root unchanged; zero growth/new resident
services; native/package qualification inherited. Fault is synthetic EIO followed
by clean sync/shutdown, not real storage/power-loss durability. R1 prepublication
pilots safely refused extra Google Drive upload links; retained unchanged. R2
uses fresh HD2 build/a32pub-r2-* with Drive temporarily quit; canonical evidence
is evidence/a3.2-publish-r2/verified-results.json; local publication releases/A3.2-publish.
Preserve ambiguous hardlinks, backups and all prior fixtures. Private QA values,
headers and signing keys excluded from publication. Craft clean-room inspection
limit recorded; no Craft binary finding claimed. Other publication/cleanup/write
failures, update/rollback, trust/custody, A2 input/sleep, current ThinkPad/physical
ARM64 and Alpha/Beta remain open; full A3 not closed; USB unchanged.


A3.2-cleanup publication cleanup error checkpoint — 22 November 2026
Verified ten QEMU workflows across x86-64/ARM64: injected partial-unlink EACCES
and final cleanup-directory-fsync EIO, same-name refusal for both/fresh retry,
ordinary/cold keyboard desktops. Unlink failure retains final+partial as two names
for one inode; final sync failure retains final alone after real partial unlink.
Both retain matching private backups/internal completion markers but no command
success receipt. Ambiguous originals unbooted; full image/backup hashes unchanged.
Eight read-only state/key/header/fsck audits, eight Root A/GPT checks and eight
image readbacks pass. Product binaries/packages/root unchanged; zero growth/new
resident services; native/package qualification inherited. Faults are synthetic
returns followed by clean sync/shutdown, not real hardware crash durability.
HD2 build/a32cleanup-r1-*; canonical evidence/a3.2-cleanup-r1/verified-results.json;
local publication releases/A3.2-cleanup. Preserve all originals, partial aliases,
private backups and older fixtures; private QA values/headers/keys excluded from
archives. Google Drive remains temporarily closed. Attached apps/settings spec is
reference only; user says ignore its completed milestone claims; verified repo
evidence controls status. Other write/header/storage failures, candidate-specific
A/B update interruption/rollback, startup recovery/trust, A2 input/sleep, current
ThinkPad/physical ARM64 and Alpha/Beta remain open. Full A3 not closed; USB unchanged.


A3.2-ab current-account update/rollback controls — 22 November 2026
Verified six QEMU case workflows across x86-64/ARM64, twenty boot attempts:
eighteen healthy plus two intentional candidate-health failures. Signed A->B,
cold B, operator RAUC-CLI rollback B->A/cold A, and real failed-builtin B health ->
automatic GRUB fallback A/cold A pass with account/shadow/full user-tree content,
mode and ownership preserved. Six read-only key/header/state/fsck audits, six
slot/GPT checks and six whole-image reads pass. Full slot A unchanged from QA
control; B payload matches good or intentionally bad signed root. Root/kernel/
native binaries unchanged except QA observer/unit and version/bad manifest data;
default shipping roots/services unchanged. QA root delta recorded separately.
Development trust and fixed-command observer only; no new end-user update/rollback
GUI, new provisioning run, interruption, hardware or production trust claim.
HD2 build/a32ab-r1-*; evidence/a3.2-ab-r1/verified-results.json; local publication
releases/A3.2-ab. Preserve all roots, signed bundles, case images, original source
and private backup paths. Do not promote badhealth fixtures. Private credentials/
headers/keys excluded. Google Drive remains closed; USB unchanged. Next proposed
candidate-specific interrupted update/rollback matrix; A3.3 trust/custody, A2
sleep/input/authorization, current ThinkPad/physical ARM64 and Alpha/Beta remain
open; full A3 not closed. Attached document milestone claims remain ignored.


A3.2-abcut mid-inactive-slot-write interruption — 22 November 2026
Verified four QEMU workflows across x86-64/ARM64: twelve healthy starts and two
actual VM stops after exactly16MiB real inactive B writes plus QA fdatasync,
before ready/activation. Original cut images frozen/unbooted/full hashes unchanged;
only verified separate copies recover. Original readonly-noload views can omit
committed receipt metadata; initial auditor assumption corrected with failed source/
log retained. Separate analysis-clone normal journal replay reveals pending,
clears recovery flag and fsck0; recovered A refuses interrupted status as ready.
Fresh full signed retry uses a new request ID, B/cold B, operator rollback A/cold A
pass with current identity/shadow/user-tree contents, mode and ownership preserved.
Two original inspections, two analysis replay and two clean recovered state audits,
six slot/GPT checks and six full-image reads pass. A unchanged; cut/analysis B have
only partial payload, retried B exact prior signed v2. Product native/kernel/default
root/services unchanged; test-only library/dropin/observer delta separately recorded.
HD2 build/a32abcut-r1-*; evidence/a3.2-abcut-r1/verified-results.json; local publication
releases/A3.2-abcut. Preserve original cut/resume/journal-view identities, QA roots,
signed bundle and private backup sources; private values/headers/keys excluded.
No physical power/cache-loss, other cut timing, GUI rollback or production trust
claim. Next other interruption boundaries; full A3/A2 input-sleep-authorization,
current ThinkPad/physical ARM64 and Alpha/Beta remain open; USB unchanged; Google
Drive closed. Attached document milestone claims still ignored per user.


A3.2-abready post-ready/activation interruption — 22 November 2026
Verified four QEMU workflows across x86-64/ARM64, ten healthy starts and two real
VM stops after full signed update, ready receipt, B activation and explicit QA
sync but before first B boot. Originals frozen/unbooted/hash unchanged; exact
separate recovery clones boot B/cold B, operator rollback A/cold A. Current
identity/shadow/full user tree/ownership preserved; unchanged ready receipt.
Two original readonly-noload and two clean recovered state/key audits, four full
image reads and four GPT/slot checks pass. Complete B exists at cut and remains
unchanged after boot/rollback; complete A matches prepared QA input. Only QA
observer differs; shipping/native/kernel/services unchanged, no product fix.
HD2 build/a32abready-r1-*; canonical evidence/a3.2-abready-r1/verified-results.json;
local publication releases/A3.2-abready. Preserve originals, recovered copies,
roots/bundles/private backups and all older fixtures. No physical power/cache-loss,
activation-write cut, all-boundary, production trust or Alpha/Beta claim. Physical
ARM64/current-build hardware and A2 input/sleep/authorization remain pending; USB
unchanged; Google Drive remains closed. Next other interruption windows.


A3.2-abrollback post-rollback-selection interruption — 22 November 2026
Verified four QEMU workflows on x86-64/ARM64, eight healthy starts and two real
VM stops after healthy updated B selects A via privileged RAUC CLI, stops RAUC
and explicitly syncs, before A reboot. Originals frozen/unbooted/hash unchanged;
exact recovery clones boot A directly and guest reboot A, no second rollback/reinstall.
Identity/shadow/full user tree/ownership unchanged, same ready receipt, current
keys work/old keys refused. Two original readonly and two clean recovered state
and key audits, four full image reads and four GPT/whole-slot checks pass.
Entire A matches prepared fixed input and stays unchanged across recovery; complete new signed QA B remains
unchanged across recovery. Rust updater completion-race fix is the explicit native exception in A/B; B
also changes the QA observer. Kernel/other native/default roots/services unchanged.
Fixed Rust source: updates-a32abrollback-r2; preserve updates-m142-r4 for historical
reproduction. Use corrected R2 candidates for future qualification; do not relabel
old accepted bytes as fixed. Both ABIs pass 13 unit tests including a deterministic old-order regression;
R1 x86 failure/pilots preserved; fresh corrected R2 workflows qualify the fix. Engineering development
trust only. HD2 build/a32abrollback-r2-*; canonical evidence/a3.2-abrollback-r2/
verified-results.json; local publication releases/A3.2-abrollback. Preserve all
originals, recovered copies, roots/bundles and private backups/old fixtures.
No during-activation-write, physical power/cache-loss, arbitrary schema downgrade,
full A3 or Alpha/Beta claim. Other trial/health/write interruption windows,
production trust/A2 input-sleep-authorization/current hardware remain open.
Physical ARM64 pending; USB unchanged; Google Drive remains closed.


A3.2-abtrial authenticated B trial interruption — 22 November 2026
Verified both QEMU architectures: four workflows, twelve healthy starts plus two
unconfirmed B attempts, real stops after successful B unlock/synced trial1 before
health Mark. Original ORDER B A/B_TRY1, no B confirmation; exact recovery clones
automatically boot A before fresh signed retry B, guest reboot B, operator rollback
A and guest reboot A. Identity/shadow/files/mode/ownership unchanged; both keys
work/old keys refuse; final clean fsck0. Two original readonly and two final state
key audits, four whole reads and four GPT/whole-slot checks pass; originals frozen
unbooted after cut/hash unchanged, slots unchanged. Install receipt remains ready
at cut (installation completed); fresh retry uses different request ID. Exact
accepted corrected A3.2-abrollback-r2 roots/updater/signed bundle reused; zero new
OS bytes/services/native changes or tests rerun. Prior13 native tests/ABI inherited.
HD2 build/a32abtrial-r1-*; evidence/a3.2-abtrial-r1/verified-results.json; local
publication releases/A3.2-abtrial. Preserve all inputs/originals/recovery copies.
Not physical/cache loss/during-env-write/schema-downgrade/full A3/Alpha/Beta.
Next A3.2 closure review and bounded blockers, A3.3 trust, remaining A2/A4, A5
internal Alpha, A6 hardening/current x86 hardware, B1 closed Beta. ARM may remain
QEMU-only for x86-beta; physical ARM64/dual-beta pending. USB unchanged; Drive closed.


A3.2 closure review — 22 November 2026
Review complete; full A3.2 remains OPEN. Thirteen prior bounded result records
match published copies; report/source review only, no new QEMU/runtime/native
build or footprint change. Finite blockers: C1 integrated corrected candidate,
package/QA separation and affected negative controls; C2 independently bootable
per-ABI install/rescue and operator qualification; C3 specified boot-state/env
failure recovery and schema1 contract. Details: A3.2-Closure-Review-2026-11-22.txt,
evidence/a3.2-closure-r1. Existing checker blocks all tracks for the labelled
engineering dossier (9/11/12 whole-candidate required gates); none promoted.
Next recommended A3.3.1 trust/custody/verification contract to inform C1/C2;
C1..C3 verification still required before A3.2 closure. No keys created/rotated.
Continue remaining A2/A4, A5 internal Alpha, A6 hardening/current ThinkPad, B1
closed Beta. ARM can stay QEMU-only for x86-beta; physical ARM/dual-beta pending.
Preserve every prior image/source/backing/private backup. USB unchanged; no
physical/cache-loss, arbitrary-schema or Alpha/Beta admission claim.


A3.3.1 trust contract —22 November2026
Design/source review and artifact consistency complete; runtime trust OPEN.
Contract: docs/A3.3.1-Trust-Contract.txt; machine policy config/release-trust/
contract-v1.json;20 acceptance cases PLANNED on both ABIs, none executed.
Retained RAUC1.13 base/options checked against versioned official docs. Separate
Dev/qualification/Alpha/Beta/rescue identities, offline custody, authenticated
index/bundle admission, purpose/time/CRL/version policy, active/fallback/rescue
rotation convergence and boot/physical limits specified. Real fingerprints and
custodians unbound; no keys created/read/rotated, no OS/keyring/LUKS/USB changes,
new service, QEMU/native/crypto test or footprint claim. Next A3.3.2 disposable
PKI and real verify/refusal qualification on both QEMU ABIs, then A3.3.3 custody/
rotation. Full A3.3/A3.2 C1..C3/A2/A4/Alpha/Beta remain OPEN; physical ARM pending.
Canonical evidence/a3.3.1-r1; local engineering publication releases/A3.3.1.
Preserve current development profiles/keys and all old artifacts.


A3.3.2 isolated trust qualification (22 November 2026): verified native and
QEMU verification/refusal checks on both ABIs, with unchanged slots, boot
selection and saved files. See [results](docs/A3.3.2-results.txt). Test keys
remain isolated; shipping trust, custody/rotation and integrated admission
remain open. Physical ARM64, Alpha and Beta remain pending.


22 November 2026 — A3.3.3 isolated custody/rotation rehearsal verified.
See docs/A3.3.3-results.txt and evidence/a3.3.3-r1/verified-results.json.
Both ABIs:41 native rotation checks,53 prior verification regression checks and44
QEMU checks including3 actual install refusals, plus8 baseline checks over two healthy A boots and independent
state/slot/GPT audits. Public policy snapshots only: actual B/rescue enrollment,
durable transition and shipping-worker admission remain C1/C2 requirements.
Fresh encrypted test keys/backup stay in internal .zuno-custody-private, outside
source/HD2/all builder exports. Never export them or QA credentials/LUKS headers.
Preserve build/a333-r2-{arm64,amd64}/root-qa.squashfs, trust.img and public fixtures.
The earlier shared-key pilot folders/logs are unaccepted; preserve separately.
No production key, managed owner, new shipping service or USB update. Managed
custody/physical offline backup and full A3.3/Alpha/Beta remain open. Next integrate
C1/C2 trust and convergence against the existing finite release gates; do not
invent another cut or claim fleet-wide revocation. Physical ARM64 pending.


22 November 2026 — C1 integrated candidate with isolated test trust verified.
See docs/C1-results.txt and evidence/c1-r1/verified-results.json. Both ABIs pass
fresh private provisioning and ordinary desktop/recovery-key cold boots, five
package refusals, nine real updater trust refusals, worker-loss/concurrent-request
checks, three full trusted installs, failed-health fallback and fresh retry.
Ordinary A/B roots contain the current verifier/updater/public policy and no
fixed QA observer or preset account password. Separate QA derivatives use actual
GPT offsets; an earlier fixed-offset ARM run is an unaccepted retained pilot.
Exact source/tool/template/root/bundle/component/full-slot/data/key/fs pins are
recorded. No extra daemon/product dependency; worker64MiB/16tasks. Artifact delta
is recorded; no idle-RAM/boot-time benchmark. Isolated authority keys stay internal
outside source/HD2/builder exports; fresh untrusted construction keys cannot admit
updates. Never export QA credentials or private LUKS header backups.
C1 engineering exit passed; full A3.2 remains OPEN for C2 independent install/rescue
and C3 boot-state recovery. Full A3.3/Alpha/Beta remain OPEN for managed custody,
authenticated rotation/real fallback-rescue convergence and other existing gates.
Physical ARM64 pending; current ThinkPad/advertised Wine scope need release-image
retests. USB unchanged. Earlier x86 pointer-test failures are retained; selecting QEMU USB absolute
tablet fixes coordinate-test routing and power clicks pass on an ordinary clone.

23 November 2026 correction: C1 ordinary paired-template B qualification is
withdrawn; C2 found the template still used a legacy B offset. fresh_gpt does
not resize roots. See docs/C1-Paired-Template-Correction-2026-11-23.txt. Preserve
old C1 artifacts/publication; C2 replacement and ordinary A/B requalification
are pending. Never use fixed offsets for root placement or infer unchanged tail
bytes are valid without auditing them. Physical ARM64 pending; USB unchanged.

23 November 2026 — C2 independent installation and rescue qualification passed
in QEMU on x86-64 and ARM64, including corrected ordinary A/B root images,
header-only recovery to a new copy, refusal cases, saved user-state checks, and
cold A/B desktop boots. See docs/C2-results.txt and
evidence/c2-r1/verified-results.json. Physical ARM64 stays pending; this does not
approve physical installation or Alpha/Beta. Next existing milestone: C3.
