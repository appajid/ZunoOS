# M10 — desktop workflow increments

Latest acceptance: **M10.9 and M10.10 complete the M10 desktop prototype in x86-64 and ARM64 QEMU**. See [M10 closure results](M10-closure.md) and `evidence/m10-release/verified-results.json`. Physical ARM64 remains pending; the ThinkPad USB is unchanged. The entries below retain historical increment results and their then-current status.

## M10.1 — native desktop workflow increment

14 November 2026. **M10.1 is verified on x86-64 and ARM64 QEMU; M10 remains open.**
Physical ARM64 stays pending. The ThinkPad USB is unchanged. These are mutable
M8-derived diagnostic profiles, separate from the retained signed M9 A/B test
images; integration of the new desktop into signed update slots remains open.

## Implemented behavior

- Files now supports keyboard paging through a bounded 512-entry listing,
  with a 4096-entry scan cap and an explicit cap status. Selection follows the
  visible page instead of becoming inaccessible below the first twelve rows.
- Ctrl+1 opens Files; Ctrl+2 opens Settings. In Files, Home/End, arrows and
  PgUp/PgDn navigate; Enter opens; Backspace goes up; F2 focuses the selected
  name; Tab cycles name, text and list. Ctrl+N starts a new note, Ctrl+S saves
  a new file, Ctrl+G creates a folder, Ctrl+R renames, Delete moves the selected
  item to Trash and Ctrl+Z restores the last Trash operation.
- Undo retains a directory capability, so immediate restoration still targets
  the original folder after navigation. It refuses destination collisions and
  never overwrites an existing file. Undo is limited to the most recent Trash
  operation in this running desktop session; it is not a persistent Trash UI.
- New-note writes are checked and fsynced; partial failed new files are removed.
  Directory changes and appearance writes are synced. This verifies clean
  reboot persistence, not arbitrary physical power-loss recovery.
- Text preview keeps original document bytes for a subsequent Save new copy.
  Only the displayed UTF-8 view is sanitized. Saving over an existing name is
  rejected. Preview/new-note size remains 8 KiB; this is not a full editor.
- F6 changes the persisted wallpaper choice. F8 opens Activity, with at most
  eight generic local file/appearance messages. It adds no resident daemon,
  notification polling or animation timer. Activity is not an application
  notification protocol implementation.
- Native rounded controls and dock edges retain ZunoOS's existing logo and
  original static artwork. No browser UI toolkit or live blur was introduced.

## FlowOS reference

The user-provided [FlowOS site](https://flowos.veloticstudios.com/) was reviewed,
including its desktop and Files screenshots. Its compact dock, calm wallpaper,
clear file navigation and unified control surfaces are recorded as interface
references in M10-plan.md. No FlowOS assets, binaries or compatibility code were
imported. Search/recent files, unified quick settings and light/dark presentation
are future increments. The site's RAM and app-compatibility statements remain
vendor claims; they do not establish ZunoOS performance or compatibility.

## Verified checks

Each architecture passes 28 real filesystem/rendering assertions in its pinned
Linux SDK. They cover a 90-file directory, keyboard paging, private file mode,
UTF-8 save/reopen bytes, overwrite/path traversal rejection, hidden/symlink
exclusion, Trash undo/collision/consumption, nested-folder restoration across
navigation, wallpaper reconstruction, field focus, Settings entry, bounded
activity overflow, invalid UTF-8 rendering and the 512-entry limit.

Each architecture also passes a two-boot QEMU sequence with 19 recorded GUI
conditions. Real keyboard/pointer actions create a note, Trash and restore it,
rename it, reject an overwrite, preserve the selected file, overflow Activity,
change wallpaper, open Settings, maximize it and commit a Rust platform setting
through IPC. Both boots power off through the desktop controls. After the
second boot the renamed note is opened again and visible in the saved preview.

The independent read-only audit checks exact saved bytes, 91 visible test files,
empty Trash after undo, absence of the old name, persisted wallpaper, UID 996,
0700 personal storage and 0600 saved file. It checks all three native payload
copies against the built binary. Read-only e2fsck checks pass. Raw serial
fingerprints, both audit records and the selection regression are required by
scripts/summarize_m10.py before acceptance. Screenshot QA inspected the restored
and rebooted notes and bounded Activity view.

The fixed persistence text is `ZunoOS M10 persistence test` (27 bytes), SHA-256
`2cb8e9873ef50c496c0d8542f745d6f6c391dcf2f361176996c8d1f8f4ecd577`.

## Resource observations

Both guests use 1024 MiB RAM, two vCPUs, a 1024x768 virtual output and no NIC.
ARM64 uses HVF on the development Mac; x86-64 uses TCG emulation. Per boot,
existing diagnostic collection waits 60 seconds after its inventory, then
samples three times five seconds apart. Figures below cover two boots/six RAM
samples per architecture. CPU figures are aggregate guest busy fractions from
four short intervals, not desktop-process-only CPU or hardware benchmarks.

| Observation | x86-64 | ARM64 |
| --- | ---: | ---: |
| Median MemTotal minus MemAvailable | 226.22 MiB | 156.27 MiB |
| Sampled RAM range | 218.66–233.60 MiB | 154.89–157.65 MiB |
| Idle aggregate CPU busy range | 0.30–0.60% | 0.00–0.20% |
| Native executable | 102,416 bytes | 135,112 bytes |
| Increase over retained M8 native executable | 4,096 bytes | 32 bytes |
| First-frame times after kernel start | 20.572 / 20.707 s | 1.445 / 1.193 s |

No additional packages or background services were added for this increment.
The existing socket-activated Rust controls/platform services are reused.
Do not compare these boot figures across HVF and TCG, extrapolate to physical
hardware, or treat them as a repeated benchmark or universal memory-budget
acceptance. M9 uses a different compressed-root/driver profile; its measurements
are not a controlled before/after comparison with these diagnostic images.

## Issues found and corrected

A rejected Save new operation reset file selection to row zero. This could make
a later action target the wrong file. Refresh now preserves the selected entry;
successful save/rename and immediate restore focus their target. Directory
navigation explicitly resets selection. The regression checks verify a rejected
save beyond the first visible page and the first rendered selection after the
GUI error. Both architecture GUI runs were repeated with the corrected binary.
Rejected pilot evidence is retained separately and excluded from acceptance.

The prior preview converted non-ASCII document bytes into its display-safe
preview before copying them to the new-note editor. Display sanitization is now
separate from stored bytes; UTF-8 save/reopen and malformed-display assertions
verify the correction. The loop module prerequisite was also corrected when
restarting the disposable builder. A test-only indentation warning was fixed;
strict C++ builds and shell/Python syntax checks pass. The toolchain emits a
nonfatal serial-LTO scheduling note.

## Remaining M10 gates

Authenticated compositor-enforced screen lock is not implemented. The existing
diagnostic session must not be represented as lockable or secure multi-user
login. A real lock needs authentication, compositor control and denial/bypass/
crash testing as its own increment. External application notifications, full
input-method integration, accessibility interfaces, additional output scaling,
unsaved-edit handling, persistent Trash browsing/restore and full text editing
remain open. The accepted GUI resolution is 1024x768 only.

The new desktop has not yet been packaged into or tested through M9's signed
A/B slots. M9's accepted artifacts remain separate. Windows compatibility is
unchanged: the earlier curated 7-Zip proof and its memory-budget limitation
remain the supported evidence; no new Windows, Android or macOS app claim is
made. Physical ARM64 remains pending, and no repeat of completed ThinkPad tests
or physical USB rewrite is required for this QEMU increment.

Reproduction: M10-reproduction.md. Machine-readable results and accepted logs:
evidence/m10/verified-results.json. Next, define the authenticated-lock and
application-notification increments with explicit failure/security checks,
followed by signed desktop integration and broader input/display checks.


## M10.2 — verified file search and folder navigation

M10.2 is verified on x86-64 and ARM64 QEMU (14 November 2026). It adds a
bounded current-folder filename filter, Ctrl+F/pointer search focus, visible
clear/no-match behavior, UTF-8-safe Backspace, selected-name synchronization
and a clipped folder breadcrumb. ASCII matching ignores case; other UTF-8
bytes match exactly. Query/result/scan/depth caps are 64 bytes / 512 results /
4096 entries / 32 open folder capabilities. No indexer, packages, background
service or polling timer is added.

Each architecture passes the previous 28 checks plus 28 new search/navigation
checks and a two-boot GUI workflow with 30 recorded conditions. Real QMP input
verifies Delete cannot enter a control byte or perform a file action while
searching, pointer clear, no matches, nested search and navigation, persistence,
Trash/restore, overwrite rejection, Settings maximize and Rust IPC. Independent
read-only audits verify exact bytes, owner/modes, 92 visible root entries,
unchanged packages/helpers and all three compiled native payload copies.

Three issues were corrected before acceptance: filtering left the old proposed
name visible, a narrow query retained a stale result-cap warning, and Delete
could append a control byte. Rejected pilot profiles/logs and their backing
chains remain separate from the final acceptance data.

The fixed binary/RAM/idle-CPU/search regression gates all passed. Detailed
measurements, source fingerprints and raw evidence are in
`evidence/m10.2/verified-results.json`. The human-readable report is
`../ZunoOS_M10_2_Verified_Results_2026-11-14.txt`, also copied to HD2's
`ZunoOS/m10.2` folder. ARM64 used HVF, x86-64 TCG, with images on USB-connected
HD2; these are not controlled hardware or internal-SSD boot benchmarks.

Final retained profiles are `build/m10.2-release-{arm64,amd64}`. They have a
fresh synthetic 90-note fixture and separate verification overlays; they are
not personal installations or signed M9 desktop integration. Physical ARM64
remains pending; the ThinkPad USB is unchanged. M10 stays open for secure lock,
application notifications, recent files, broader input/scaling/accessibility
and signed-slot integration.


## M10.3 — verified desktop appearance and preferences

M10.3 is verified on x86-64 and ARM64 QEMU (14 November 2026). A native
Appearance panel provides desktop light/dark palettes, independent Calm/Purple
wallpaper choices, F7/header entry, keyboard/pointer controls and an entry to
the existing Rust-backed System Settings application. The color scheme applies
to desktop surfaces; other applications retain their own presentation.

Preferences use bounded nonblocking/no-follow reads and private exclusive
candidate files followed by fsync, atomic rename and directory fsync. The
personal-root capability is used even when browsing nested folders. Unit tests
verify malformed values, nonregular destinations, symlinks, hardlink isolation,
bounded collisions, private modes, cleanup and descriptor stability. The prior
wallpaper in-place write and blocking/symlink-following read are replaced.
Clean reboot persistence is accepted; arbitrary power-loss behavior is not.

Each architecture passed 93 native checks: the earlier two 28-check suites and
37 appearance/preference checks. Actual QEMU workflows passed 42 recorded
conditions across two boots per architecture. Independent read-only audits
confirm exact preference/note bytes, ownership and private modes, no temporary
preference files, unchanged packages/helpers and three native payload copies.
Before/after manifests confirm patching preserved the entire personal directory.
Light/dark and post-reboot screenshots were visually inspected.

A test assumed /proc inside the minimal compiler SDK; it now inspects descriptors
directly. An early QEMU pilot sent F7 before launcher focus returned from
Settings; the accepted runner waits for actual focus events. Rejected pilot
evidence and backing chains are retained separately. Both accepted runs use
fresh overlays over unchanged master images.

All fixed executable/RAM/idle-CPU/search gates pass. Raw measurements and
accepted source fingerprints are in `evidence/m10.3/verified-results.json`.
The human-readable report is `../ZunoOS_M10_3_Verified_Results_2026-11-14.txt`,
also copied to HD2's `ZunoOS/m10.3` folder. Final read-only masters are under
`build/m10.3-release-{arm64,amd64}`. These are diagnostic-derived development
profiles with the inherited 90-note fixture, separate from signed M9 images.
No package, service, background watcher or animation timer was added.

M10 remains open for secure lock, application notifications, recent files,
broader input/accessibility/scaling and signed-slot integration. Physical
ARM64 remains pending; the physical ThinkPad USB is unchanged. HD2 timing
observations are not controlled physical-device or internal-SSD benchmarks.


## M10.4 — verified Recent files and startup recovery

14 November 2026. Recent (F9/header/Home) retains eight bounded relative paths,
with keyboard/pointer selection, read-only previews and a persistent Clear
operation that preserves documents. Reopening preserves the Files draft, folder
and query. Rename updates paths; Trash prunes them. Private atomic metadata,
no-follow directory capabilities and bounded regular-file reads reject unsafe
or malformed targets without a background indexer or watcher.

Both x86-64 and ARM64 passed 148 native checks, 53 recorded GUI conditions
across three boots each, and independent filesystem/data/package/payload audits.
History persisted, nested previews worked, and clearing survived reboot without
document loss. All inherited 90 seed documents remained byte-identical.

A third-boot x86-64 pilot exposed the inherited nominal ten-second compositor
socket guard. The repaired startup-only helper checks compositor liveness and
waits within finite bounds; eight guard tests and real 20-second delayed-start
QEMU regressions passed on both architectures. Normal images have no forced
delay. The existing shared-runtime 0750/XDG-0700 warning remains documented.
Rejected pilots are retained separately, with original backing chains.

Median observed idle guest RAM was 218.57 MiB on x86-64 TCG and 157.40 MiB
on ARM64 HVF. Executables are 118864 and 135160 bytes respectively. All
predeclared executable-growth, RAM, idle CPU and search-scan gates passed.
No package or service was added. Boot observations on external HD2 are not
controlled physical-device benchmarks; see the report for ranges and limits.

Accepted read-only masters: `build/m10.4-fixed-{amd64,arm64}` on HD2.
Evidence: `evidence/m10.4/verified-results.json`. Report:
`../ZunoOS_M10_4_Verified_Results_2026-11-14.txt`, also in HD2 `ZunoOS/m10.4`.
M10 remains open for authenticated lock, external notifications, broader
input/accessibility/scaling and signed-slot integration. Physical ARM64 remains
pending; the ThinkPad USB is unchanged. Windows apps were not re-certified.


## M10.5 — verified compact Quick Settings

14 November 2026. Quick Settings opens through F5/header/Home and reuses the
existing Rust controls service for explicit network/audio snapshots, 25/50/75%
output requests, mute toggle and Refresh. It links to existing Network, Audio,
Appearance and native System Settings. Theme toggle persists through the same
private atomic preferences. F5/Escape returns to the prior page; Files drafts,
queries and location are preserved. Opening cancels unconfirmed power actions.

Snapshots are explicitly labelled as the last reply, invalidated on control
requests and accepted only after a complete successful STATUS response with
ordered nonempty sections. Requested volume is never presented as measured
hardware output. Busy requests are refused without a queue. Oversized replies,
malformed protocol and unavailable controls fail visibly. The existing fixed
70-second deadline is now enforced even when data keeps arriving; incomplete
or timed-out replies cannot report success. No automatic polling, package,
service, indexer or idle timer was added.

Each architecture passed 193 native checks: 148 retained desktop checks,
44 Quick Settings/socket/parser/navigation/render assertions and a real-time
streaming-peer deadline regression (approximately 70.3 seconds on each target).
Both passed 104 recorded GUI conditions across three clean QEMU boots.
Independent full virtual-byte comparisons and read-only disk audits verified
exact files, private metadata/modes, empty history/Trash, unchanged packages
and helpers, all native payload copies and three saved boot logs per target.
Personal-directory manifests before and after patching matched exactly.
Actual screenshots on both targets were visually inspected.

Median observed idle guest RAM: x86-64 TCG 216.64 MiB (-1.93 versus M10.4),
ARM64 HVF 159.12 MiB (+1.72). Executables: 122960 and 135168 bytes (+4096/+8).
Maximum sampled idle guest CPU was 0.59%/0.20%. Maximum native 90-note search
scan was 5.234/0.622 ms. All predeclared gates passed. Boot first-frame timings
were 74.674/21.501/37.137 seconds on x86-64 and 16.287/30.140/2.745 seconds on
ARM64. These external-HD2 observations depend on I/O/cache/acceleration; they
are not physical-device speed guarantees or evidence of improved boot time.

The M10.4 startup repair is retained byte-for-byte, with readiness markers on
all six normal boots; its delayed-start tests were not rerun or re-counted.
The inherited runtime-directory XDG mode warning remains. QEMU has no physical
Wi-Fi or audio output in this fixture: command delivery, unavailable-audio
feedback and recovery were tested; physical sound/networking were not certified.
Output controls use card 0 Master, without automatic device discovery.

Accepted read-only HD2 profiles: `build/m10.5-release-{amd64,arm64}`. Evidence:
`evidence/m10.5/verified-results.json`. Report:
`../ZunoOS_M10_5_Verified_Results_2026-11-14.txt`, also in HD2 `ZunoOS/m10.5`.
M10 remains open for authenticated lock, external notifications, broader
input/accessibility/scaling and signed M9 integration. Physical ARM64 remains
pending. The ThinkPad USB is unchanged; Windows apps were not re-certified.


## M10.6 — verified keyboard focus and shortcut guide

14 November 2026. Home, Quick Settings, Appearance and Power now have visible
keyboard focus, bounded Tab/Shift+Tab/arrows/Home/End navigation and Enter/Space
activation. Initial forward/reverse Tab selects the first/last control. Home's
default activation opens Files. Shift state is forwarded through Wayland/XKB.
F1/Home opens a two-page shortcut guide. It captures launcher input and returns
to the originating page and field, preserving Files names, drafts, queries,
selections and directory location. The guide is not a compositor-enforced lock.

Power choices are staged separately from Confirm. Repeated activation of a
choice cannot confirm it; empty Confirm sends nothing. Cancel and navigation
clear pending choices. Source review found Activity keyboard/header and Ctrl+2
retaining a pending choice, still requiring confirmation. These routes now clear
it and have three explicit regressions. Rejected initial pilots, source snapshots
and backing chains are retained; their writable overlays were deliberately
stopped and may be unclean. Accepted fixed profiles are fresh M10.5 clones.

Both architectures passed 255 native checks: the 192 earlier assertions, 62 new
keyboard/guide/power-safety checks and the real-time streaming-deadline regression.
The latter was rerun on current sources and disconnected at about 70.2 seconds.
Three clean QEMU boots per target passed 166 recorded workflow conditions,
including actual Shift+Tab, guide capture around an unsaved draft, focused
activation, staged/repeated/cancelled power without a service request, and older
Files/search/Trash/Recent/appearance/Settings IPC/maximize regressions.

Independent complete virtual-byte comparisons and read-only ext4/data/package/
payload audits passed on both targets. Exact saved note/nested bytes, all 90
seed documents, private metadata/modes, empty history/Trash, preferences, unchanged
packages/helpers and three native copies were verified. Entire personal-directory
manifests matched before/after patching. Dark/light guide and focus screenshots
spanning both architectures were inspected. The acceptance validator was corrected
from two to four theme actions: the older two shortcut toggles plus the new two
focused activations. Raw logs and final preference bytes support that count;
no runtime/image changes were made for this validator correction.

Median idle guest RAM: x86-64 TCG 220.28 MiB (+3.64 versus M10.5); ARM64 HVF
154.47 MiB (-4.65). Executables: 127056/135200 bytes (+4096/+32). Maximum sampled
idle CPU: 0.69%/0.10%; maximum native 90-note scan: 25.110/0.843 ms. All fixed
resource gates passed. First-frame timestamps: x86-64 20.771/19.116/24.244 seconds;
ARM64 44.561/2.469/1.125. HD2 I/O/cache and acceleration affect these observations;
they are not physical benchmarks or evidence of a controlled boot-speed gain.
No package, service, indexer, watcher or idle/animation timer was added.

Accepted read-only masters: HD2 `build/m10.6-fixed-{amd64,arm64}`. Evidence:
`evidence/m10.6/verified-results.json`. Report:
`../ZunoOS_M10_6_Verified_Results_2026-11-14.txt`, also in HD2 `ZunoOS/m10.6`.
Rejected profiles: `build/m10.6-release-*`, with evidence in
`evidence/m10.6-initial-pilot`. Preserve original backing paths.

M10 remains open. This is keyboard access for the named panels, not an
accessibility API, screen reader, IME, every-layout/application or display-scaling
certification. Authenticated lock, external notifications, broader input/scaling
and signed M9 integration remain separate. The inherited shared-runtime XDG
warning remains; startup helper bytes are unchanged. Physical ARM64 remains
pending, ThinkPad USB unchanged; physical sound/networking and Windows apps
were not re-certified. These remain diagnostic development fixtures.


## M10.7 — verified Network and Audio keyboard access

15 November 2026. Network has focused Interface/SSID/masked Password/Connect/
Disconnect/Refresh controls, Tab/Shift+Tab and field-Enter advance without send.
It no longer routes password Tab into an unrelated Files field. Text entry uses
32-byte interface/SSID and 63-byte password caps, UTF-8-safe Backspace and local
validation aligned with the existing Rust protocol. Connect is separately
activated. Busy, invalid and unavailable-before-send requests retain the draft
password; an accepted complete local transport send empties the field even if
the service later rejects it. That is not proof of connectivity or secure erasure.
No request bodies or passwords are logged. Files drafts and queries stay intact.

Audio has requested-level/Mute/Refresh focus. Slider Left/Right changes by five,
Home/End sets 0/100, and Enter/Space explicitly applies; editing a target sends
nothing. The value is labelled requested, not measured. Pointer slider apply is
preserved within actual bounds; outside/gap clicks send nothing. Card 0 Master
hardware failures remain visible. F1 now has three bounded guide pages.

A new regression reproduced field/focus divergence after pointer Next in Help:
the password field returned, but the next Tab restarted at Interface. Focus now
initializes from the restored Network field. Pre-fix sources/test/log are retained
under `evidence/m10.7/before-guide-focus-fix`. A strict indentation warning was
also fixed before image testing. An initial QEMU runner waited for a focus log
that the field-Enter path does not emit. The corrected runner verifies the
visible Connect outline and no request before explicit activation. Partial
pilots were deliberately stopped and moved into each profile's
`pilot-observability` subtree, with the same unchanged raw backing masters and
no child overlays. Their filesystems may be unclean; they are not accepted runs.
No OS sources or masters changed for that GUI-checkpoint correction.

Both architectures passed 309 native checks: 254 retained assertions, 54 new
form/socket/secret/bounds/guide/render checks and the real-time streaming-deadline
regression on current sources. Three clean QEMU boots per target passed 250
recorded conditions, including masked typing, actual Shift+Tab, Help capture,
field advance without send, an absent synthetic interface's service rejection,
refresh, explicit Audio apply/mute errors, and all prior Files/search/Trash/
Recent/appearance/keyboard/power/Settings IPC regressions. Serial logs contain
neither the synthetic password nor its wire hex. No physical network or audio
success is implied by these no-NIC/no-audio fixtures.

Independent full virtual-byte comparisons and read-only filesystem/data/package/
payload audits passed. All 90 seed documents, exact saved bytes, private modes,
empty history/Trash, preferences, unchanged packages/helpers and three native
copies were verified. Entire personal-directory manifests matched before/after
patching. Actual Network/Audio/guide screenshots spanning both architectures
were inspected; native render tests separately cover both palettes.

Median idle guest RAM: x86-64 TCG 228.70 MiB (+8.42 versus M10.6); ARM64 HVF
159.49 MiB (+5.02). Executables: 135280/135208 bytes (+8224/+8). Maximum sampled
idle CPU: 0.79%/0.20%; maximum native 90-note search scan: 6.769/0.636 ms. All
predeclared gates passed. First-frame timestamps: x86-64 20.337/19.347/20.462
seconds; ARM64 3.974/1.136/1.055. HD2/cache/acceleration affect observations;
these are not controlled physical benchmarks or boot-speed guarantees. No
package, service, indexer, polling watcher or animation/idle timer was added.

Accepted read-only HD2 masters: `build/m10.7-release-{amd64,arm64}`. Evidence:
`evidence/m10.7/verified-results.json`. Report:
`../ZunoOS_M10_7_Verified_Results_2026-11-15.txt`, also in HD2 `ZunoOS/m10.7`.
Preserve accepted masters/overlays/audits/backing paths and the separate rejected
pilot evidence. Physical ARM64 remains pending; ThinkPad USB unchanged. Physical
Wi-Fi/sound and Windows apps were not re-certified. Mac app support is absent.
M10 remains open for authenticated lock, notifications, broader input/scaling/
accessibility and signed M9 integration. WPA2 request entry is not scanning or
enterprise/open/WPA3/device-discovery support. Append/Backspace editing is not
full caret/selection/clipboard/IME certification. The inherited XDG warning and
startup helper policy are unchanged; these remain diagnostic development fixtures.


## M10.8 — verified persistent Trash recovery

15 November 2026. F4 / Files Trash bin opens an on-demand private Trash browser
with 128-item/4096-entry bounds, keyboard paging, separate recovery-name field,
read-only 8 KiB previews and whole-folder recovery. Restore targets Personal root
only, using no-overwrite rename and fsync of both directories. Original nested
paths are not reconstructed. Current numeric Trash IDs propose a valid basename;
opaque/unsupported names use a safe fallback. Recovery names remain bounded to
80 ASCII bytes, rejecting hidden names and traversal. No permanent deletion or
empty-bin action, persistent index, package, service or idle timer was added.

Files drafts/query/folder remain unchanged by Trash previews/recovery. No-follow
capabilities and leaf checks reject unsafe/special entries; folder contents are
not traversed. Selection/name/preview clear after a successful move, preventing
repeat activation from restoring another entry. Matching immediate Undo is
invalidated; other existing Undo behavior is unchanged. Data persists using
existing on-disk Trash entries rather than a metadata migration.

Both architectures passed 351 native checks: 308 retained assertions, 42 new
recovery/filesystem/security/bounds/render/descriptor checks and the current
streaming-deadline regression. Three clean QEMU boots per target passed 264
recorded conditions, including all earlier workflows and this new sequence:
create/trash/preview a note on boot one; observe it after reboot, refuse a
collision with renamed.txt, restore as recovered-note.txt on boot two; preview
that recovered file and observe empty Trash on boot three. Recent is finally
cleared again. Screenshots spanning both architectures were inspected.

Independent complete disk-state comparisons and read-only audits verify exact
19-byte recovered content, mode 0600/UID 996, original note bytes unchanged,
90 unchanged seed documents, empty Trash/history, preferences, unchanged packages/
helpers and all native payload copies. Before/after patch manifests match the
entire inherited personal directory. The final test state has 93 visible entries.

The initial ARM64 ELF crossed a 64 KiB linker-padding boundary and failed the
unchanged 24 KiB growth gate (200752 bytes). Before patching images, the inherited
kernel config was read-only verified as 4 KiB. The ARM64 build now uses explicit
4 KiB maximum ELF page alignment and separate code. Both executables pass header
checks for PIE, four 4 KiB-congruent load segments, read-only/executable/writable
separation, no writable-executable loads, non-executable stack and RELRO header.
All six accepted guest boots report page size 4096. Original oversized files,
layout and log are retained in evidence/m10.8/linker-padding-before-fix. No size
gate was relaxed. Option semantics: [GNU ld Options](https://sourceware.org/binutils/docs/ld/Options.html).
These ARM64 binaries target the verified 4 KiB kernel profile; 16/64 KiB kernels
require separately aligned builds and tests. File padding is not code/RAM cost.

Median idle guest RAM: x86-64 TCG 224.37 MiB (-4.33 versus M10.7), ARM64 HVF
157.00 MiB (-2.49). Executables: 143472/143416 bytes (+8192/+8208). Maximum
sampled idle CPU: 0.79%/0.20%; maximum native 90-file search: 6.380/1.302 ms.
All predeclared resource gates passed. First-frame timestamps: x86-64
22.837/19.102/20.235 seconds; ARM64 46.160/2.615/1.536. External HD2/cache/
acceleration affect these observations; they are not controlled physical or SSD
benchmarks or boot-speed improvement claims.

Accepted read-only HD2 masters: `build/m10.8-release-{amd64,arm64}`. Evidence:
`evidence/m10.8/verified-results.json`. Report:
`../ZunoOS_M10_8_Verified_Results_2026-11-15.txt`, also in HD2 `ZunoOS/m10.8`.
Preserve all manifests, workflow/evidence overlays, audits and backing paths.
Physical ARM64 remains pending; ThinkPad USB unchanged; physical network/audio
and Windows apps were not re-certified. These remain diagnostic development
fixtures, separate from signed M9 slots. M10 stays open for authenticated lock,
notifications, broader input/accessibility/scaling and signed-slot integration.
The inherited shared-runtime XDG warning remains; startup helper is unchanged.
