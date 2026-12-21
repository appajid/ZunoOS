# ZunoOS — M10 Complete: Verified Desktop Prototype Results

15 November 2026

Status: M10.9 and M10.10 verified on x86-64 and ARM64 in QEMU. The full M10
desktop prototype milestone is complete within the scope and limits below.
This is not a production OS release or physical hardware certification.
Physical ARM64 testing remains pending. No ThinkPad USB update is part of this work.

## Implemented scope

M10.9 adds the freedesktop application notification protocol to the existing
C++ desktop process: eight bounded plain-text notifications, replacement,
timeouts, close signals, F3/badge display and dismissal. No new notification
daemon, periodic idle polling, markup, action buttons or notification history.
The protocol advertises body text only. Messages are bounded and replacement/
close operations are constrained to the sending connection.

M10.10 adds compositor-enforced session locking with a socket-activated C++ PAM
helper, bounded Latin compose input, qualified desktop sizes/scales and native
AT-SPI interfaces. C++ remains responsible for rendering/interaction; the existing
Rust services retain capability-based file access, Settings verification and
signed update coordination. There is no browser shell or GTK widget desktop.
The ATK/AT-SPI bridge, two small private buses, registry and on-demand discovery
broker are included in resource measurements. A minimal registry package keeps
the unused GNOME/dconf/schema stack out of the runtime.

Locking hides normal workspace/fullscreen/panel/input surfaces in the compositor.
An interrupted shell or compositor restart in the same boot retains the lock.
Wrong credentials leave it locked. The helper checks the fixed session account,
peer identity and PAM account rules, bounds input/time/processes and wipes secret
buffers on a best-effort basis. Experimental fixtures use the publicly known
synthetic password ZunoTest42: this is a session-lock prototype, not production
account provisioning, boot authentication, disk encryption or a security audit.

Right Alt starts compose; apostrophe then e produces é. UTF-8 entry rejects
controls and respects byte limits. This qualifies US/Latin compose, not a full
IME or multilingual font system. CJK notifications can display missing-glyph
boxes. The display floor is 1024×768 logical pixels. Qualified additional modes
are 1280×800 at 1× and 2048×1536 at 2× (1024×768 logical). Two-times output is
compositor upscaling of logical shared-memory buffers, not native-density text.
800×600 is rejected. ARM64 is qualified with the retained 4 KiB kernel/ELF profile;
16/64 KiB kernels and mobile layouts remain unqualified.

The accessibility adapter publishes bounded current roles, names, text, focus,
checked state, window-relative bounds and native actions. Password text/length
are concealed; retired launcher objects become defunct, including on lock.
The standard org.a11y.Bus discovery path is tested as well as direct bridge
startup. Sandboxed app identities may publish their own interface but cannot
query or invoke other app controls; trusted session consumers can. This is
bounded native-interface coverage, not full Orca/EditableText/global-coordinate,
multi-seat/multi-output or complete assistive-technology certification.

## Verification design

Each architecture runs 401 native assertions, one independent 70-second streaming
deadline case, 30 authentication cases, 52 notification protocol assertions,
13 accessibility model assertions and 15 Rust runtime tests. Repeated runs are
not added to those counts. QEMU normal workflows cover three clean boots and
273 checkpoints per architecture; security workflows cover two boots and 48
checkpoints each. Live tests cover notifications, actual composed text,
wrong/correct passwords, shell death, compositor restart, native accessibility
actions, hidden/password objects and sandbox denial boundaries. Separate
standard-discovery fixtures differ only in the root test observer's environment;
production native binaries/configuration match the canonical images.

Stopped normal, security and standard-discovery overlays are exported through
isolated APFS clones; the original backing chains stay untouched. Every virtual
byte is compared before independent read-only filesystem/package/payload/data
inspection. Seed note bytes, private modes and owner UID remain preserved.
The retained systemd StateDirectory policy normalizes the seed group from 996
to effective service group zuno-app (988), resolving its existing drop-in override.
An actual sandboxed-app read of the private note is denied. Metadata is not
claimed wholly byte-identical across that expected group normalization.

Display capture must wait for a settled compositor scanout, verify actual
maximized pixels and distinguish the Help page from Home. A configure log alone
is insufficient. Earlier snapshots taken before presentation are retained but
not accepted as visual evidence. Display writes receive separate stopped-disk
checks after full virtual-byte export comparisons.

Signed integration adds six cases across both architectures: provisioned old M9
to M10, current M10 to M10, and a correctly signed M10 candidate with a corrupt
built-in Settings manifest falling back to old M9. Settings now lives inside
its OS slot at /usr/lib/zunoos/settings, so execution and verification follow
the same signed version. The persistent legacy app cache is installed/verified
with the old slot's runtime, fingerprinted, and retained for rollback.
Successful new desktops exercise notifications, Rust IPC, trusted document
selection/read-only descriptors, lock/unlock, note writes and Trash. Independent
audits verify exact old/new authenticated slot payload hashes, boot flags, cache metadata and
saved document/Trash bytes. The twelve earlier M9 negative/power-cut scenarios
remain historical evidence; they are not presented as rerun against M10.

Earlier signed fixtures logged an unused EFI automount failure because the trimmed
Linux FAT codepage module was absent. This also appeared in historical M9 BIOS
evidence. AB4's BIOS boot configuration instead uses the explicit root,
boot-state and state mounts with systemd.gpt_auto=0, avoiding unwanted partition
automount discovery. All three final BIOS scenarios verified that the unwanted EFI probe and failed
mount were absent. The signed OS payloads
remain byte-identical to AB3; this is a boot-configuration revision. It does not
qualify general-purpose Linux FAT/removable-media support in the reduced signed
flavor. The canonical desktop retains its full driver set.

The signed fixture is QEMU-only with curated virtual-device modules, and excludes
the optional Wine layer. The canonical x86-64 desktop retains its existing Wine
packages. Windows application execution and physical drivers are not requalified
by the signed native-only fixture. No macOS application compatibility or ARM64 Windows-app translation is added.

## Fixes and rejected pilots

Fixed authentication input-length handling, UTF-8/compose handling, accessibility
bridge initialization ordering, null bounds pointers, stale object retirement,
private bus policies and the built-in Settings path. The yescrypt PAM helper
needed a measured 64 MiB cap: the original 16 MiB cap produced an actual OOM.
The helper remains socket-activated rather than resident at idle. Runtime package
pruning removed unused accessibility desktop dependencies. The Rust health
controller retries idempotent slot confirmation within its bounded health loop
when an individual confirmation command times out; it does not treat a corrupt
Settings manifest as healthy.

The first x86-64 signed migration failed after installing the new slot because
its virtual 9p inbox transport had no channel available when local filesystems
were mounted. Both modules were retained, but the trimmed initramfs did not load
them early. A separate AB3 x86-64 revision preloads those existing modules before
root startup; its final signed cases passed before acceptance. AB2 x86-64 failure
logs and partial disk remain rejected and preserved. ARM64's three accepted
AB2 scenarios remain separate and unchanged.

An ARM64 legacy health failure was traced to missing virtual entropy: the old
UEFI VM reported no EFI RNG protocol and timed out on slot confirmation. Adding
a standard virtio RNG lets that same unchanged old OS slot confirm immediately.
Final signed cases include that device. Two x86-64 old-M9 rollback preconditions hit the original eight-second
confirmation limit before staging any candidate; those runs remain rejected.
The explicit-mount BIOS experiment removed the unrelated EFI automount and
confirmed that unchanged old slot about two seconds after its first frame.
Accepted AB4 scenarios use the same boot configuration consistently, without
altering old OS-slot payload bytes or increasing its timeout. These are observed
functional runs, not a controlled timing comparison or a repeated cold-start
availability certificate. Normal QEMU writeback caching retains
flush/fsync semantics; unsafe caching is not used. Slow write-through/concurrent
I/O pilots remain rejected partial tests, not power-loss qualification.

Heavy HD2 I/O also caused one correct-password request to reach its seven-second
client deadline; it stayed locked. The unchanged candidate passed a fresh run
with the same credential/checks after reducing concurrency. Arbitrary stalled
storage availability is not certified. A compiler-only loop-device writeback
throttling adjustment unblocked developer audits; it did not change target OS
settings or physical disk flush policy. Developer orchestration and missing
observer-device mistakes remain recorded separately from accepted runs.

## Performance interpretation

Predeclared gates: executable growth ≤32 KiB versus M10.8; shared accessibility
adapter ≤64 KiB; executable plus adapter ≤240 KiB; broker ≤64 KiB/6 MiB idle PSS;
new runtime packages ≤12 MiB; whole-guest median idle growth ≤32 MiB; idle CPU
≤3%; bounded 90-file search ≤500 ms. ELF checks require PIE/shared, RELRO,
non-executable stack and no writable executable load segment.

The test host is an Apple M2 Max Mac using QEMU 11.1.2, ARM64 HVF and x86-64
TCG, with two virtual CPUs and 1 GiB assigned guest RAM. These measurements do
not certify booting/running with only the measured used-RAM amount assigned.
Normal workflow sampling is nine observations across three boots. Standard
broker discovery is a separate one-boot/three-sample observation with the broker
already running. These resource series use the canonical native desktop, rather than claiming
identical measurements for the separate signed recovery fixtures.
RAM is (MemTotal − MemAvailable)/1024 in MiB; CPU comes from successive
aggregate /proc/stat deltas with idle and I/O-wait excluded from busy time.
Whole-guest usage includes all buses and registry processes;
it is not the sum of selected small processes. All timing is on USB-connected
Macintosh HD2 during developer activity. First-cache initialization can take
several minutes under load; these runs do not establish fast physical boot or
controlled SSD boot benchmarks. Signed roots precompute loader caches before
signing. Report the two sampling methods separately rather than selecting the
lowest result.

## Recorded resource observations

| Observation | ARM64 | x86-64 |
|---|---:|---:|
| Normal idle median (MiB) | 167.20 | 224.35 |
| Change versus M10.8 (MiB) | +10.20 | -0.02 |
| Maximum 90-file scan (µs) | 404 | 2692 |
| Maximum normal idle CPU | 0.20% | 0.92% |
| Standard-discovery idle median (MiB) | 159.66 | 243.03 |
| Standard-discovery change (MiB) | 2.66 | 18.66 |
| Activated broker PSS (MiB) | 2.23 | 2.10 |
| Native executable (bytes) | 168,416 | 172,600 |
| Shared accessibility adapter (bytes) | 39,480 | 39,496 |
| Added installed runtime package size (KiB) | 2,871 | 2,758 |

Normal first-frame observations were ARM64 17.82/43.63/17.03 seconds and x86-64
102.34/74.11/97.25 seconds. They include the stated storage/load constraints and
are not release boot-speed promises. The standard-discovery run uses a different
cache/lifecycle state; its memory results must not replace the normal series.

The partition-discovery switch is documented by systemd:
https://www.freedesktop.org/software/systemd/man/latest/systemd-gpt-auto-generator.html
It disables the GPT auto-generator; required fixture mounts remain explicitly configured.

## Accepted artifacts and proof locations

Canonical read-only desktop masters on Macintosh HD2:
- /Volumes/Macintosh HD2/ZunoOS/build/m10.10-release-arm64/rootfs.ext4
- /Volumes/Macintosh HD2/ZunoOS/build/m10.10-release-amd64/zunoos-m8-thinkpad-bios.img

ARM64 also uses its sibling vmlinuz, initrd.img and evidence.vfat. These are QEMU
qualification profiles, not an instruction to overwrite the ThinkPad USB.
Signed native-only integration profiles are build/m10-ab2-arm64 and
build/m10-ab4-amd64. The latter reuses AB3's exact signed OS payloads and adds the
BIOS explicit-mount boot configuration. Earlier AB2/AB3 x86 images and precondition
failures remain preserved as separate pilots. All prior accepted M10.1–M10.8
masters/backing chains and the user's restored desktop-preview image are retained.

Machine-readable completion: evidence/m10-release/verified-results.json.
Fresh full-file image/binary/bundle readback: evidence/m10-release/final-artifacts.json.
Each stopped-disk audit and full virtual-byte comparison has an individual JSON
and log. Final signed results: evidence/m10-ab2/final-matrix-guest-results.json and
six per-scenario independent *-audit.json files. Display render results and
stopped-disk audits use *-display-render-* names. Final manual visual review is
recorded in evidence/m10-release/visual-review.json. Rejected early captures,
load/timeouts and developer orchestration failures are retained, not counted as
accepted runs. The accepted x86 current-slot scenario exercised actual timed-out
confirmation calls followed by successful retry and the full remaining desktop
workflow. The ARM64 accessibility model also passed ASAN/UBSAN; leak detection
was disabled, so this is not a complete leak audit.

Every final artifact has a SHA-256 value; public package/registry/module/boot
provenance is copied into evidence/m10-release/artifact-provenance. Bulk images,
test overlays and source package live on HD2. Source, reports and small evidence
remain in the existing local repository; the retained active compiler VM uses
the configured internal-SSD exception. Private development signing keys remain
internal and are excluded from the source/evidence archive.

## What is complete and what remains pending

M10.1–M10.8 historical increments are retained and their 350 native regressions
are included in the final 401-assertion suite. M10.9 adds real bounded application
notifications. M10.10 closes the declared session-lock, compose input, display,
native accessibility and signed-desktop integration gates on both QEMU targets.
The completion statement applies to this desktop prototype scope only.

Physical ARM64 remains pending. New M10 features are not physically qualified;
the ThinkPad USB is unchanged. Mobile layouts, full multilingual IMEs/fonts,
full assistive-technology coverage, production account/boot/disk security,
production hardware/installer/recovery qualification and broader compatibility
remain future gates. Earlier Windows-app results and memory limits remain in
M7; neither fresh Windows-app execution nor ARM64 Windows translation nor macOS
application support is claimed here. Historical M9 power-cut/negative tests are
not presented as rerun M10 cases. Controlled physical boot-speed benchmarks and
arbitrary-storage-stall availability remain unqualified.
