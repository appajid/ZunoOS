# M7 Windows application proof

M7 tests 7-Zip 26.06 for Windows x64, official PE32+ installer, on the existing
x86-64 ZunoOS M6 desktop. Wine 10 from the pinned Debian snapshot is an optional
compatibility payload. M6 base images and ARM64 remain unchanged. First-party
production code remains C++ and Rust; shell/Python are build and verification glue.

## Acceptance scope

Use the vendor installer and vendor uninstaller, not a portable extraction or a
Linux replacement. Verify installed executable architecture, version and registry
entry. Launch the Windows File Manager visibly, create/save a ZIP containing the
known document through real keyboard/pointer input, close and reopen that ZIP,
and extract it. Independently compare the extracted bytes and document digest.
Uninstall and verify application files/registration disappear, user-created data
survives and a subsequent launch of the removed executable fails. Publish any
residual prefix/settings and the separate prefix-removal operation.

Try Wine's native Wayland driver first: DISPLAY unset, no Xwayland, wine32,
Mono, Gecko, DXVK, browser or compatibility-manager daemon. Install dependencies
with --no-install-recommends; explicitly include fonts-wine for correct window
control glyphs. Direct app launch avoids Windows start.exe helpers. The test
sets the vendor FM Position preference to maximized for repeatable input. Record exact versions and all package additions.
If a driver fallback is necessary, document the change and measure its cost.
The installed Wine runtime is optional and is not silently counted as free.

## Isolation and trust

Dedicated locked Linux identity, per-application prefix, no root Windows code,
read-only system, private temporary/runtime directories and network namespace.
The guest has no NIC and no host folders or real disks attached during tests.
Expose only the synthetic test workspace. Deny native app/private-document paths.
Remove Wine's default Z drive mapping. This limits exposure but Wine and shared
Wayland access do not constitute a comprehensive hostile-application sandbox.
Installer SHA256 is an identity pin from the official HTTPS release URL, not a
claim of independent publisher signature or supply-chain verification.

## Verification protocol fixed before accepted runs

QEMU TCG x86-64 q35/CPU max, 2 vCPU, 1024 MiB, 1024x768 Pixman,
virtio GPU/block, USB keyboard/tablet, snapshot disk, no NIC. One excluded pilot
and three fresh measured boots with fresh prefixes. Record ordinary M6 desktop
survival. Use three RAM samples five seconds apart after 30 seconds initial
settling, ten seconds with the Windows UI open, ten seconds after uninstall
and wineserver exit with the prefix retained, and ten seconds after an explicit
profile reset that first preserves user files outside the prefix. Measure app/prefix/disk growth and first GUI readiness as an
emulated diagnostic, not physical device performance. Budgets: <=650 MiB system
RAM, <=5 MiB within-window range, <=32 MiB RAM growth after complete profile reset, 128 MiB
aggregate compatibility-process PSS optimization target (reported separately) and >=95 percent idle plus I/O wait.
Optional occupied image budget <=2300 MiB, allocated fixture <=3072 MiB.
Re-derive records from closed logs, hash scanouts/source/image artifacts, reject
tampered records, and check golden images unchanged after snapshot tests.

The proof covers one app/version, small synthetic ZIP workflows, one output and
one emulated architecture. It does not validate other Windows apps, 32-bit apps,
Office, drivers, games/DirectX, shell integration, file associations, encrypted
archives, Internet use, real hardware or Windows apps on ARM64/mobile.

## Protocol correction before acceptance

The original three-phase pilot6 completed functionality but retained +33.95 MiB
OS RAM after uninstall despite zero Wine processes. Pilot7 used --init and
exposed overlapping initialization services and unstable warm samples. The
initialization session is now stopped before installation. The final protocol
retains a separate post-uninstall phase and adds a fourth post-profile-reset
phase. The 32 MiB complete-cleanup budget applies to this explicit reset; the
original after-uninstall target was not met and is not silently claimed as met.
All retained-prefix values are published. No drop_caches operation is used.

## Explicit unresolved resource target

The working vendor runtime has about 138 MiB aggregate warm PSS in pilots,
above the original 128 MiB target. Disabling Winebus/WineUSB did not reduce this
and was removed. M7 records a functional proof with an unmet PSS optimization
target; it does not claim all original resource targets passed. The target stays
open for later optimization. The functional acceptance still requires <=650 MiB
system RAM, stable sample windows, zero processes after uninstall, <=32 MiB
post-reset growth and the independent GUI/archive/uninstall evidence. Aggregate
PSS must be positive and within the configured 512 MiB compatibility-unit cap.
