# M10 desktop workflow increments

Current status: all ten desktop prototype increments are verified within the
documented x86-64/ARM64 QEMU scope. See M10-closure.md and
evidence/m10-release/verified-results.json. Physical ARM64 remains pending;
historical open-status text below records the plan at each earlier increment.

M10.1: a bounded native file list with keyboard paging, keyboard file actions,
immediate no-overwrite Trash undo, durable local writes, byte-preserving text
previews/copies, persisted wallpaper shortcut and bounded in-process activity
feedback. Test filesystem failure/security boundaries in both Linux SDKs and
exercise actual keyboard/pointer workflows in x86-64 and ARM64 QEMU. Inspect
screenshots and record resource observations. No physical USB changes.

M10 remains open after this increment: authenticated compositor-enforced screen
lock, application notification delivery, input-method integration, accessibility
interfaces, additional display scaling and integration with signed M9 images.
An activity list is not a freedesktop notification server. A screensaver overlay
is not a secure lock. Physical ARM64 stays pending.

FlowOS reference reviewed 14 November 2026:
https://flowos.veloticstudios.com/ — inspected the desktop and Files screenshots.
Use a calm wallpaper, compact centered launcher/dock, clear navigation and
familiar file/settings controls as design references. Keep ZunoOS branding and
original assets, with native rounded controls and no live blur/animation cost.
Prioritize search/recent files, unified quick settings and light/dark appearance
in subsequent small increments. Store, driver installation and compatibility
layers require separate measured implementation gates. The website's 128 MB
and cross-platform compatibility statements are vendor claims, not ZunoOS
measurements or verified dependencies. No FlowOS binaries/assets were imported.


M10.2 scope (14 November 2026): bounded, event-driven filename search inside
the current folder, Ctrl+F/pointer focus, UTF-8-safe Backspace, visible clear
control, explicit no-match state, and a clipped Personal/folder breadcrumb.
Keep the existing 512-result/4096-entry scan bounds and add a 64-byte query
bound plus a 32-directory capability-depth bound. Search matches ASCII case
insensitively and other UTF-8 bytes exactly; it is not a locale-aware recursive
index. Prevent file-action shortcuts while the search field owns keyboard
focus. Synchronize the selected name after filtering. Clear stale filters
when navigating or after successful create/rename/restore.

Acceptance requires strict builds and the original 28 checks plus new focused
regressions on each architecture, real QEMU pointer/keyboard search workflows
and clean reboot persistence, independent filesystem/package/payload audits,
visual inspection and measured binary/RAM/idle-CPU/search observations. Use
new HD2 clones of the verified rebuilt baselines; preserve all original goldens.
No packages or resident services are added. Physical ARM64 remains pending.

M10.2 resource gates, fixed before QEMU acceptance: native growth at most 16 KiB
per architecture; median idle RAM increase at most 32 MiB over the same-HD2
rebuilt profile; measured idle aggregate guest CPU at most 3%; and bounded
native filtering of the 90-entry QEMU fixture at most 500 ms per scan. These
are prototype regression gates, not physical-device performance guarantees.


M10.3 scope: desktop-only light/dark palettes and a unified native Appearance
panel, F7/header entry, existing System Settings launch, and durable separate
wallpaper/color preferences. Reuse existing C++/Rust services with no packages,
indexer, daemon or animation timer. Preferences use bounded, nonblocking,
no-follow reads and private atomic replace/fsync writes at the personal root.
Test malformed/special-file preferences, collisions, nested folder capability
routing, byte/mode/owner preservation and both rendered palettes. The separate
System Settings application keeps its own presentation; this is desktop theming.

M10.3 acceptance: both older 28-check suites plus focused preference/render
checks in both SDKs; fresh HD2 images and actual two-boot QEMU workflows,
light/dark screenshots, pointer and keyboard controls, preference persistence,
Files/search/Trash/IPC regressions, and independent read-only disk/package/
payload audits. Preserve M10.2 goldens. Physical ARM64 stays pending.
Resource gates fixed before QEMU results: native growth <=16 KiB over M10.2,
median idle RAM growth <=32 MiB over M10.2, idle guest CPU <=3%, and native
90-entry search scans <=500 ms. Timings on USB-connected HD2 remain observations,
not controlled physical or SSD benchmarks. M10 remains open for its other gates.


M10.4 scope: private, persistent recently opened previews, with at most eight
root-relative paths (2048 bytes per path; at most 32 directories). A native
Recent view opens with F9/header/Home, supports keyboard/pointer selection,
and previews regular files without disturbing the current Files draft/folder.
No indexer, watcher, package or service is added. Metadata is bounded, versioned,
length-prefixed, private and atomically replaced. Paths reject traversal,
hidden components, symlinks during reopening and nonregular targets. Rename
updates exact/subtree paths, Trash prunes them, and unavailable entries are
pruned on attempted reopen. Clear history keeps documents and clears the Recent
preview; it is not secure erasure. History is pathname-based, not inode tracking.
Existing hidden internal metadata names cannot be created as notes through Files.

Acceptance: all 93 prior native checks plus focused codec/path/preview/privacy/
rename/Trash/descriptor/render checks on both SDKs; fresh HD2 images, actual
multi-boot QEMU workflows including persistence and clear/reboot, independent
read-only filesystem/package/payload/metadata audits and screenshot inspection.
Predeclared gates: executable growth <=24 KiB over M10.3, median idle RAM growth
<=32 MiB, idle guest CPU <=3%, native 90-entry filter scans <=500 ms. Physical
ARM64 remains pending; signed M9 integration and other M10 gates stay separate.


M10.4 startup repair: the third x86-64 pilot boot exposed an inherited
ExecStartPost socket guard with a nominal ten-second limit, which terminated
Weston just before it became ready under I/O load. Replace only this startup
guard with a bounded 1800 x 50 ms readiness check, compositor-liveness checks,
and explicit readiness/failure markers; set the session start-job bound to
150 seconds. Keep the existing group/socket access policy. Validate ready,
delayed, missing/dead and symlink cases, rerun fresh three-boot GUI tests on
both targets and a separate delayed-compositor QEMU regression. No idle daemon
or unconditional production delay is added. Preserve the rejected pilot and
its diagnostic overlay/backing chain.

M10.5 scope: event-driven Quick Settings (F5/header/Home), bounded network/audio
snapshot from the existing Rust controls service, explicit refresh and output
presets (25/50/75 percent) plus mute toggle, desktop light/dark and links to
Network, Audio, Appearance and System Settings. Never infer hardware success
from a requested value. Invalidate snapshots when controls change; display
unavailable/refresh-needed states rather than stale live status. Preserve Files
drafts, query and location. No automatic polling, new daemon or package.
Retain all prior native suites; test real socket success/error/busy/bounds,
malformed/truncated status, unavailable controls and navigation/rendering on
both targets. Fresh M10.4 HD2 master clones, three-boot QEMU workflows and
independent audits are required. Resource gates fixed before measurements:
executable growth <=24 KiB, median idle RAM growth <=32 MiB over M10.4, idle
CPU <=3%, native 90-note search <=500ms. QEMU status/command delivery does not
certify physical networking or sound. Physical ARM64 pending; USB unchanged.


M10.5 verification also includes a real-time streaming-peer regression on each
architecture: continuously arriving data must not extend the existing fixed
70-second request deadline. Both tests passed without a runtime delay in normal
operation. All earlier suites plus 44 Quick Settings checks and this regression
make 193 native checks per target. See M10-report.md for verified results.

M10.6 scope: visible native keyboard focus, bounded Tab/Shift+Tab/arrow/Home/End
navigation and Enter/Space activation for Home, Quick Settings, Appearance and
Power. Home's default keyboard action becomes Files. Power confirmation must
remain a separate explicitly focused action; opening other panels cancels it.
Add a bounded two-page F1 keyboard guide with pointer/keyboard next/back/close.
The guide captures input and restores the originating page and field without
mutating Files drafts, queries, selections or folder location. This is keyboard
access groundwork, not an accessibility API, screen reader or IME certification.
No package, service, indexer or animation/idle timer. Preserve M10.5 goldens.
Acceptance: retain 193 earlier native checks including the streaming deadline,
add focus/guide/power-safety regressions on both SDKs, three actual QEMU boots
per target and independent read-only data/package/payload audits and visual QA.
Predeclared gates: native executable growth <=24 KiB and median idle RAM growth
<=32 MiB over M10.5, idle guest CPU <=3%, native 90-note search <=500 ms.
Use HD2 masters and separate test overlays. Physical ARM64 pending; USB unchanged.

M10.7 scope: bounded keyboard focus for Network and Audio, real Shift+Tab,
form-field/Connect/Disconnect/Refresh navigation, masked password editing,
UTF-8-safe Backspace and frontend bounds matching the existing Rust protocol.
Busy/unavailable/rejected-before-send Wi-Fi requests retain the draft password;
clear it only when a complete request is accepted by the local transport. A
connection request is not proof of connectivity. Avoid unrelated Files-field
routing while Network owns focus. Audio supports a bounded requested-level
slider (Left/Right +/-5, Home/End 0/100) with explicit Enter/Space apply, plus
Mute and Refresh; label the value as requested, not measured. Preserve pointer
controls and Files drafts. Expand F1 guide to three bounded pages.
No package, service, polling/indexer or animation timer. Preserve M10.6 masters.
Acceptance: all 255 prior native checks, new socket/form/secret/bounds/render
regressions on both SDKs, three-boot QEMU input/error/persistence workflows,
independent disk-state comparisons/read-only audits and screenshot inspection.
Predeclared gates: executable growth <=24 KiB and median idle RAM growth <=32 MiB
over M10.6, idle guest CPU <=3%, native 90-note search <=500ms. Bulk data stays
on HD2. Physical ARM64 pending; no ThinkPad USB change or Wi-Fi/audio certification.

M10.8 scope: persistent on-demand Trash browser (F4 / Files button), bounded
128-item/4096-entry scan, keyboard paging, separate recovery-name field and
read-only 8 KiB previews. Restore regular files/folders to Personal root using
no-overwrite rename; preserve content/ownership/modes. Original nested paths
are not reconstructed. Propose a basename from current three-number Trash IDs,
otherwise a safe recovery name. No permanent delete or empty-bin operation.
Existing immediate Undo remains; restoring its entry invalidates stale Undo.
Clear selection after success to prevent repeated activation restoring a second
item. Preserve Files drafts/query/folder, reject unsafe/special entries and
symlinked Trash directories, do not create storage during browsing. No metadata
index, package, service or idle timer. Persisted Trash entries survive reboot.
Acceptance: 309 prior native checks plus new restore/preview/collision/security/
limits/descriptor/render checks on both SDKs, three QEMU boots with cross-boot
Trash recovery and collision refusal, read-only data/package/payload audits,
full disk comparison and screenshots. Gates: native growth <=24 KiB and idle
RAM median growth <=32 MiB over M10.7, idle CPU <=3%, native 90-file search
<=500ms. HD2 stores bulk data; physical ARM64 pending and ThinkPad USB unchanged.

M10.9/M10.10 final candidate scope (15 November 2026): bounded standard desktop
notifications on a restricted session bus; explicit Super+L compositor lock with
fixed-account PAM authentication, crash fail-closed behavior and no diagnostic
root-autologin bypass. Passwords/notification bodies must not enter logs. Test
notification replacement, ownership, expiry, closure, malformed arguments and
bounded queue; masked unlock, wrong/correct password, app-input isolation,
shell/compositor restart while locked and post-unlock document operation.
Retain every native file/keyboard/panel suite and three-boot document regressions.
Qualify explicitly bounded compose input and display sizes/scales; do not claim
full IME, screen-reader or physical hardware certification. Signed M9 desktop
integration is a separate still-open integration gate unless directly rerun.
Bulk candidate images stay on HD2 and all older accepted images stay immutable.
Predeclared final-candidate resource gates: <=32KiB executable growth over M10.8,
<=32MiB median idle memory growth, <=3% idle CPU, 90-note search <=500ms. Count
added session-bus and on-demand authentication resources honestly. A lock must
not be accepted merely because its normal password path works. Test-only known
password applies solely to experimental synthetic fixtures. No USB update.

Full-M10 closing work includes the standard AT-SPI accessibility interface and
integration with signed M9 A/B images. Use an in-process native adapter through
the existing ATK/AT-SPI bridge; do not import GTK widgets or a full desktop.
Keep native rendering and an event-driven main loop. Publish only visible bounded
controls/text, protect password values, retire hidden/locked objects, and restrict
the accessibility bus so sandboxed apps can serve their own interface without
reading or activating another app's controls. Verify standard discovery, roles,
text, focus/state changes, native actions and denial boundaries on both targets.
This is a bounded native-interface qualification, not every screen-reader/IME
combination or a mobile layout certification. Retain compose and keyboard tests.
Additional budget, declared before integrating this adapter: shared native adapter
<=64KiB; desktop executable growth <=32KiB over M10.8; combined own desktop+adapter
code <=240KiB; newly added runtime packages <=12MiB installed size, no GTK. Keep
whole-guest median idle growth <=32MiB and idle CPU <=3%. Count all accessibility
bus/registry processes; do not hide them from footprint measurements. Verify
signed install/rollback with saved native documents and the current desktop,
using internal development keys only. Physical ARM64 remains pending.
Built-in Settings must follow the signed OS slot. Move its verified executable and
manifest to /usr/lib/zunoos/settings and make both the Rust verifier and service
execute that same path. Keep persistent /opt user-app state unchanged so an older
M9 slot can still use its original cache after rollback. Test actual upgrade from
an existing M9 image, not only two identical new desktop payloads. The separate
native-only A/B qualification flavor retains M9's optional-Windows-layer limit;
the canonical x86-64 desktop image keeps its existing Wine packages. Do not claim
Wine execution was requalified in that native-only update flavor.

Accessibility closure budget (declared before integration): a separate event-driven
C++ discovery broker may add at most 64 KiB and 6 MiB idle PSS. It exports only the
fixed accessibility bus address and read-only status; no document contents. The
standard ATK/AT-SPI adapter is shared by native roles. No GTK widgets are added.
All added processes remain subject to the existing 32 MiB desktop idle-memory
regression gate; broker/registry/bus costs must be included, not hidden as helpers.

Signed M10 integration qualification is six new scenarios across the two targets:
actual provisioned M9 -> M10 upgrade, M10 -> M10 signed-slot update, and rollback
of a correctly signed M10 image whose built-in Settings manifest is corrupt.
Each successful current desktop must exercise notifications, IPC, trusted document
selection, lock/unlock and native document/Trash writes. Inspect stopped disks for
slot hashes, boot flags, old-cache preservation and saved data. The twelve earlier
M9 scenarios remain historical M9 evidence; do not claim unsigned/wrong-arch or
power-cut scenarios were rerun against M10 unless separately executed. The old
M9 cache must first be installed and verified with that old slot's own runtime,
then fingerprinted before upgrade; an empty factory cache is not a meaningful
legacy-app preservation test. All test clones and signing outputs stay on HD2,
while private development keys remain internal.
