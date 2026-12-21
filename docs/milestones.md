# ZunoOS milestone status

Historical baseline: 14 November 2026. Current desktop release-readiness track: A1 (19 November 2026); see docs/Release-Readiness-Checklist.txt. M15.1/M15.2 are local desktop labels; original roadmap M15 mobile experiments remain deferred. No milestone is accepted solely because a
script or document has been written. Codex owns design, implementation,
verification, testing, bug fixes and regression checks.

| Milestone | State | Evidence or remaining gate |
|---|---|---|
| M0 Build contract | Accepted for console prototype | Locked inputs, working Linux builder, both architecture plans, clean checkout tests and recorded limitations; see M0-M1 report |
| M1 Minimal boot | Accepted in QEMU | Two fresh rootfs builds and passing console boot checks per architecture; hashes, package inventories and serial logs saved |
| M2 Baseline report | Accepted for final QEMU console images | Six measured boots, eighteen stable RAM snapshots, positive filesystem checks, no boot warnings/errors; report and raw evidence verified |
| M3 Graphics session | Accepted for QEMU graphics preview | Six measured dual-architecture boots, visible input changes, stable idle/warm RAM, three logout modes and two forced failure cleanups; final image and evidence audits pass |
| M4 Native app and IPC | Accepted for QEMU native app prototype | Six measured boots, typed IPC and denial checks, responsive pause/crash recovery, three logout modes on each target, image and evidence audits pass |
| M5 Application contract | Accepted for QEMU application contract prototype | Six measured boots, manifest/integrity and authorization checks, picker grants/denials/cancel, state restore and pending revocation, repeated cleanup and independent image/evidence audits pass |
| M6 Shell increment | Accepted for QEMU desktop shell prototype | Six measured boots, ordinary and warm-up workflows, pointer controls on both targets, resource/permission checks, minimum-size resize, read-only image and independent evidence audits pass |

| M7 Windows proof | Functional proof verified in x86-64 QEMU with PSS limitation | Three fresh-prefix vendor install/GUI save/reopen/uninstall workflows, independent ZIP and image audits, native desktop regression and profile cleanup pass; 128 MiB aggregate Wine PSS target remains unmet |

| M8 Physical hardware | Partial x86-64 verification; incomplete | ThinkPad display/input/window controls, Wi-Fi/DNS, five S3/Wi-Fi cycles and separate post-wake display/input/stereo verified; file/Trash persistence and three cold-boot measurements verified. One isolated USB detection miss recorded; cause unproven; Ethernet untested/no cable; real ARM64 pending. See M8-readiness.md |

| M9 Update recovery | Accepted for disposable QEMU prototype on both architectures | Twelve real boot/install/rejection/fallback/interruption cases with independent disk/data audits; signed A/B roots, no idle updater daemon. Physical ARM64 remains pending; production security/deployment gates remain open. See M9-report.md |

The remaining M10–M15 milestones are defined in the approved architecture
document. No desktop release date is committed. Hardware-specific checks stay
unverified until actually run on identified hardware.

Acceptance is limited to the documented virtual-device profiles. M2 validates a
settled console baseline and M3 validates one native Wayland surface and session
lifecycle. M4 validates a C++ app and Rust service with typed IPC and restart
recovery; see `M4-report.md` and `M4-design.md`. M5 validates a single
manifest-driven application lifecycle and curated read-only file grants; see
`M5-report.md` and `M5-design.md`. A complete desktop, physical-device performance,
Windows applications
and mobile behavior remain unverified. See `M3-report.md` and `M3-design.md` for
the current graphics scope; historical build limits remain in `M0-M1-report.md`.

M6 validates a native launcher, Settings entry and window controls on one virtual
output. See `M6-report.md` and `M6-design.md` for accepted scope and the historical
M3 resource comparison. It remains a prototype with a trusted desktop/broker.

Desktop preview expansion (13 November 2026): C++ workspace/app grid/dock, static
wallpaper persistence, private file browsing/new notes, network/audio/power
controls and a socket-activated Rust broker pass the documented x86-64 and
ARM64 QEMU workflows. Optional x86-64 7-Zip install/launch/stop/remove also passes.
This is a preview increment, not acceptance of the remaining M9–M15 gates. The
updated image's physical ThinkPad and ARM64 checks remain outstanding. See
Desktop-Preview-Verification.txt and ThinkPad-Desktop-Preview-Test-Guide.txt.

Round 3 resolves the physical F10 report as action-key mapping and verifies
basic analog stereo output after the explicit-dB correction. See
ThinkPad-Round3-Findings.txt. Volume calibration and capture are not accepted
from this playback observation. Round 4 proves S3 entry/exit but lacks a
connected Wi-Fi baseline. Bounded recovery passes virtual-radio tests;
physical connected-network cycles remain pending. See ThinkPad-Round4-Findings.txt
and ThinkPad-Final-Test-Guide.txt.

Round 5: two connected-baseline S3 cycles regained association/DHCP. The first
also has a post-wake digest match, audio and window-control observations.
The reported third-attempt failure followed a diagnostic Wi-Fi profile
replacement, not a recorded third S3 entry. Setup validation/rollback and
automatic failure capture address that evidenced path. Five final-image
physical cycles remain open; see ThinkPad-Round5-Findings.txt.

Round 6 verifies five physical ThinkPad connected S3/Wi-Fi cycles with
post-wake DNS and known-file digest success, without service restarts. A sixth
wake is recorded without its post-wake transfer. User scope was choices 3
and 5 only: broader post-wake audio/input checks, file persistence, Ethernet,
three matched cold boots and physical ARM64 remain open. See
ThinkPad-Round6-Findings.txt.

Round 8 verifies custom-text, rename and Trash persistence plus the three
final-image cold-boot measurement logs. First frame median 11.055 s excluding
firmware/bootloader; median sampled MemTotal minus MemAvailable 348.27 MiB.
One isolated USB detection miss remains unexplained. M8 is incomplete: Ethernet,
broader post-wake audio/input and real ARM64 gates remain pending.

Round 9 verifies a dedicated post-wake display/input/stereo check. Settings
F10/maximize/restore follow kernel-proven S3 exit; audio completed with saved
yes response. Recorded audio target is -30 dB, differing from user-reported
level 2. USB detection reliability and physical ARM64 remain open; Ethernet
is explicitly untested because no cable is available. M8 remains incomplete.

USB detection investigation: issued MBR/embedded boot header matches exactly;
ten fixed-location read passes and FAT -n check pass. No boot-code rewrite or
repair is justified by current evidence. The user confirmed a single ThinkPad detection miss across all testing;
monitor for recurrence. Mac absence following safe eject is not an independent fault.
ARM64 current-image QEMU workflows, unit/security checks and saved-result audit
pass; physical ARM64 remains pending with no device available. See
USB-Detection-Investigation.txt.

M9 verifies signed verity bundles and real GRUB slot selection in isolated QEMU
profiles. Idle RAM observations: x86-64 210.65 MiB, ARM64 159.95 MiB; root images
397.67/400.76 MiB respectively. These are profile-specific observations, not
physical benchmarks. The ThinkPad USB is unchanged. See M9-report.md and
evidence/m9/verified-results.json for accepted scope and recovery limits.

| M10 Desktop workflow | In progress; M10.1–M10.8 verified on x86-64 and ARM64 QEMU | 28 filesystem/render assertions per target, two-boot GUI and independent data/permission audits; keyboard paging, immediate Trash undo, durable file writes and bounded Activity. Authenticated lock, application notifications, broader input/scaling/accessibility and signed-slot integration remain open. See M10-report.md |

FlowOS desktop/Files reference is recorded in M10-plan.md. M10.1 adds no
resident daemon or packages; physical ARM64 remains pending and the ThinkPad USB
is unchanged. See evidence/m10/verified-results.json for scoped measurements.


M10.2 (14 November 2026): verified native current-folder filename search and
folder breadcrumbs on x86-64 and ARM64 QEMU. 56 native checks per target,
two-boot GUI workflows with 30 recorded conditions each, independent package/
payload/data/permission audits and fixed footprint/resource gates pass.
No new packages, service or indexer. Final profiles and bulk tests are on HD2;
physical ARM64 remains pending and the ThinkPad USB is unchanged. M10 remains
open. See M10-report.md and evidence/m10.2/verified-results.json.


M10.3 (14 November 2026): desktop light/dark palettes, native Appearance panel
and private atomic preference persistence verified on both QEMU architectures.
93 native checks and 42 recorded GUI conditions across two boots per target,
independent data/package/payload/permission audits and all resource gates pass.
No new package, service or timer. Masters/tests are on HD2. Physical ARM64
remains pending, the ThinkPad USB is unchanged, and M10 remains open. See
M10-report.md and evidence/m10.3/verified-results.json.


M10.4 (14 November 2026): persistent bounded Recent files and read-only previews
verified on both QEMU architectures. Each passed 148 native checks and 53 GUI
conditions across three boots, with independent filesystem/data audits. Fixed
an inherited startup timeout; eight guard tests and delayed-start QEMU runs
passed on both architectures. All footprint/resource gates pass. Accepted
masters: HD2 `build/m10.4-fixed-{amd64,arm64}`. Physical ARM64 remains pending;
ThinkPad USB unchanged; M10 remains open. See M10-report.md and
`evidence/m10.4/verified-results.json`.


M10.5 (14 November 2026): compact event-driven Quick Settings, explicit status
snapshots, output/mute requests, theme toggle and existing-settings links
verified in x86-64 and ARM64 QEMU. Each passed 193 native checks and 104 GUI
conditions over three boots, independent full disk-state comparisons/audits
and all resource gates. No new package/service. Read-only masters on HD2 at
`build/m10.5-release-{amd64,arm64}`. Physical ARM64 remains pending; ThinkPad USB
unchanged; M10 remains open. See M10-report.md and evidence/m10.5/verified-results.json.


M10.6 (14 November 2026): visible keyboard focus and two-page F1 guide verified
on both QEMU architectures. Fixed pending-power retention on Activity/Ctrl+2
navigation. Each passed 255 native checks, 166 GUI conditions over three clean
boots, complete disk-state comparison, read-only audits and all resource gates.
No new package/service. Accepted HD2 masters: `build/m10.6-fixed-{amd64,arm64}`;
initial `m10.6-release-*` pilots are rejected and preserved. Physical ARM64
pending; ThinkPad USB unchanged; M10 remains open. See M10-report.md and
`evidence/m10.6/verified-results.json` for scope and limits.


M10.7 (15 November 2026): Network/Audio keyboard focus, bounded form/secret
handling, explicit requested-volume apply and third F1 guide page verified on
both QEMU architectures. Fixed password Tab/retention and Help focus restoration.
Each passed 309 native checks and 250 GUI conditions across three clean boots,
full disk comparisons/read-only audits and all resource gates. No new package
or service. Accepted HD2 masters: `build/m10.7-release-{amd64,arm64}`. Rejected
checkpoint pilots remain in their `pilot-observability` subtrees. Physical
ARM64 pending; ThinkPad USB unchanged; M10 open. See M10-report.md and
`evidence/m10.7/verified-results.json` for limits.


M10.8 (15 November 2026): persistent on-demand Trash browser, bounded previews,
root-only no-overwrite recovery and keyboard controls verified on x86-64/ARM64
QEMU. Each passed 351 native checks, 264 GUI conditions over three clean boots,
full disk comparisons, independent audits and all resource gates. ARM64 linker
padding fixed within the verified 4 KiB kernel profile; ELF permissions verified.
No new package/service/indexer. Accepted HD2 masters:
`build/m10.8-release-{amd64,arm64}`. Physical ARM64 pending; ThinkPad USB unchanged;
M10 open. See M10-report.md and evidence/m10.8/verified-results.json for limits.


M10.9–M10.10 (15 November 2026): full M10 desktop prototype scope verified on
x86-64 and ARM64 QEMU. Bounded freedesktop notifications, compositor session
lock/PAM helper, Latin compose, qualified logical/display scaling, native AT-SPI
and standard discovery pass, with 401 native assertions plus deadline/auth/
protocol/accessibility/runtime checks per architecture. Three normal and two
security boots per target, display scans, independent state audits and six
signed upgrade/rollback scenarios passed. Fixed virtual inbox initialization,
BIOS unwanted automount and bounded update-confirmation retries. Resource gates
pass; full artifact readback and source/evidence package recorded. Canonical
masters: HD2 build/m10.10-release-{arm64,amd64}. Signed native-only fixtures:
build/m10-ab2-arm64 and build/m10-ab4-amd64. M10 closes as a QEMU desktop
prototype, not a production release. Physical ARM64 remains pending; ThinkPad
USB unchanged. See M10-closure.md and evidence/m10-release/verified-results.json.


M11 (15 November 2026): bounded Windows compatibility expansion verified in
x86-64/ARM64 QEMU. C++ Windows controls and Rust fixed-command broker/helper
qualify Notepad++ 8.9.9.1 portable native x64/classic ARM64 through Wine 10
Wayland. Two fresh-prefix editor save/reopen/stop/remove workflows per target,
four stopped-disk editor audits, three native boots and 270 GUI checkpoints
per target passed. 401 native + 36 panel assertions and nine Rust tests per
architecture. Fixed ARM PAC/BTI startup, O_NOFOLLOW architecture flags, profile
removal and ARM 4 KiB ELF layout. Median idle RAM 218.29 MiB x64 / 163.04 MiB
ARM64; desktop binary unchanged. Translation evaluation completed but neither
profile met all gates: full runtime roundtrip worked but footprint exceeded
budget; thin runtime failed startup. Translation remains excluded/unsupported.
Accepted masters: HD2 build/m11-quiet-amd64 and build/m11-final-arm64. Preserve
all backing chains. Physical ARM64 pending; USB unchanged; no production or
M11 signed-update integration claim. See M11-results.txt and verified-results.


M12 (16 November 2026): installer/encrypted-state qualification passed on
x86-64 BIOS and ARM64 EFI QEMU using Linux 7.3.4-zuno-m12. This is a native-only,
regular-file virtual-disk installer prototype, not a physical/production release.
Two unique installs and seven refusal cases per target; real user/recovery/wrong
key boots, new-password PAM unlock, signed B update, failed-B fallback, prompt
interruption/recovery and modified-signature rejection passed. Native GUI data,
paths/types/content hashes and mode/UID/GID fields were independently checked.
Header destruction/restoration passed on isolated clones. Native binaries and
54 reused source files match accepted M11; new Rust installer is under 512 KiB.
Settled RAM: x64 233.66 MiB (control 219.18); ARM64
167.71 MiB (control 168.89). Quiet CPU/resource and root
footprint budgets passed. Native C++ desktop bytes unchanged. Optional Wine and
translation are excluded; M11 compatibility profiles retain their own results.
Physical ARM64 and physical M12 ThinkPad installation remain pending; USB unchanged.
See M12-results.txt, M12-reproduction.txt and evidence/m12-k734r2/verified-results.json.


M13 (16 November 2026): bounded reliability/budget qualification passed on
x86-64 Q35 BIOS/TCG and ARM64 EFI/HVF QEMU, 2 CPUs/1 GiB. Both completed
30-minute soaks, three firmware boots, real 600 MiB pressure and GUI save,
contained 96 MiB OOM, three broker and three Settings recoveries, repeated
GUI/PAM/IPC checks and independent stopped encrypted-state/GPT/root audits.
Signed virtual graphics and QEMU LPC PM fixes allow three genuine x86 sleep
cycles with visible lock/PAM/input/files and clean shutdown. Native resume
policy no longer assumes USB diagnostic paths. RAM late medians: x86
218.31 MiB; ARM 157.84 MiB. Original budgets retained after
R16/R17 failures; bounded allocator cache and volatile journal policy verified.
Native system-root growth zero; changed effective drivers/policies require
production system-slot/signed A-B integration. Canonical HD2 R20 profiles and
public modules are preserved. Virtual ARM deep sleep is unsupported/unqualified;
physical ARM64 and physical M13 ThinkPad tests pending; USB unchanged. Native-only
profile, no fresh Windows requalification or production acceptance. See
M13-results.txt, M13-reproduction.txt and m13-final/verified-results.json.


M14.1 (16 November 2026): bounded normal system-slot integration verified on
x86-64 and ARM64 QEMU. Six workflows each cover normal/recovery boot, signed
upgrade, bad-candidate fallback, unforced module reload and signature refusal.
Independent user-tree/GPT/slot/initrd/component audits and complete candidate
readbacks passed. The qa2 package carries signed graphics/LPC modules and bounded
resource/native-resume policies inside ordinary slot roots, without M13 boot
overrides. A versioned Rust helper calls RAUC Mark directly and validates its
slot reply, fixing a false fallback exposed by full-status timeouts. Frame/data/
IPC/built-in checks and 8/45/90-second limits remain. Three Rust tests/ABI and
4 KiB/W^X/NX/RELRO checks pass. Idle medians: x86 216.41 MiB / ARM
155.54 MiB; CPU/root-growth gates passed. Fourteen inherited
project ELFs remain M12-identical; only the Rust updater intentionally changes.
Canonical HD2 profiles: m14-r5-arm64 / m14-r6-amd64. M14 release review stays open; QA
agents/synthetic credentials/development trust remain. Physical ARM64 and new
ThinkPad tests pending; USB unchanged. Native-only profile; separate M11 Windows
results are not requalified. See M14.1-results.txt and final acceptance index.


M14.2 bounded slow-install lifecycle verified in sixteen QEMU workflows across
x86-64/ARM64. Canonical candidates: HD2 build/m142-r5-{arm64,amd64} and matching
stage folders; acceptance evidence/m14.2-r5/verified-results.json. Preserve all
masters, case images, stage roots, manifests and original paths. R1/R2/R3/R4 are
unaccepted preflights, retained; R1 ARM child completed/unmounted before its
coordinator was stopped, R2 compiled only. R3 is a pre-runtime service-query failure review; its waiting
coordinators were stopped, payload child allowed to finish naturally. R4 fails
closed on uncertain worker queries. R4 ordinary update exercised real pending
but its legacy synchronous driver could not consume it. R5 uses byte-identical
R4 OS inputs with a pending-aware controller; no timeout/budget is raised.
Canonical Rust source updates-m142-r4.
An on-demand worker retains installation ownership beyond a 180-second caller
notification window (pending=75), refuses overlapping work and uses request-specific
atomic receipts. Real RAUC stall/continuation, worker loss/retry and stale-ready
receipt regression tests passed on both architectures, with private data intact.
The forced install-client kill is removed; a disk can remain pending indefinitely.
This is bounded lifecycle correctness, not a universal install-duration or heavy-I/O
throughput qualification. No GUI update flow is introduced. QA agents, synthetic
credentials/development trust remain. Production approval, physical ARM64/current
ThinkPad remain pending; USB unchanged. Fourteen native ELF files and kernel
remain M12-identical; Rust updater changes. No new Windows/macOS or physical
suspend qualification. See docs/M14.2-results.txt; local publication releases/M14.2.


M14.3 bounded service-account runtime isolation is verified in ten QEMU workflows
across x86-64 and ARM64. Canonical HD2 profiles: build/m143-r3-{arm64,amd64}
and matching stage folders; acceptance:evidence/m14.3-r3/verified-results.json.
Preserve masters, all case disks, bundles, readbacks and original paths. R1
oversized-probe and R2 GUI focus-controller pilots are unaccepted and retained.
R3 corrects controller focus; OS/root/stage bytes remain R2-identical. The Rust
QA helper rebuild has explicit unsafe scope and warnings denied; binary identity
is verified in both ABI SDKs. Canonical helper source:tests/m143/runtime-probe-r3.rs;
agent and boundary shell remain tests/m143/agent-r2.sh and session-isolation-r2.sh.
Config-only zuno-session-isolation0.14.3+qa1 adds private0700 runtime folders and
one mandatory Wayland socket bind for Settings. Compositor restart rebinds the
endpoint; missing source refuses startup. All fifteen inherited project ELFs,
M14.2 updater, kernel, normal initrd and signed M13 drivers remain unchanged.
Actual UID/group denial, GUI grant/reopen/restart, resource limits, recovery,
signed update/fallback/refusal and independent state/payload audits pass. No new
idle daemon. Same-UID clients remain mutually unisolated; session/a11y bus policies
remain separate; retained RuntimeDirectoryPreserve=yes is not full login-lifetime
compliance. QA fixtures/development trust remain. Physical ARM64/current ThinkPad
and production M14 release pending; USB unchanged. No new Wine/translation,
macOS, mobile or physical suspend qualification. See docs/M14.3-results.txt and
HD2 releases/M14.3 for bounded scope, measured footprint and source/evidence.


M14.4 bounded compositor teardown correctness is verified across x86-64 and
ARM64 in ten QEMU workflows. Canonical HD2 profiles:build/m144-r3-{arm64,amd64}
and matching stages. Acceptance:evidence/m14.4-r3/verified-results.json. Preserve
all immutable masters, test disks, source proofs, manifests and original paths.
R1 is an unaccepted warning/controller pilot; R2 a rejected source-layout guard
preflight. Neither replaces R3. Their files remain retained, possibly unclean
where a partial VM required stopping after its observer exited.
The new private Weston plugin explicitly owns close-fade view/deferred callback
lifetimes and reaps tracked removed surfaces before layer finalization. Original
layer diagnostics stay enabled. Package zuno-compositor-fixes0.14.4+qa3 installs
module plus service override; original system module is retained unchanged. New
plugin source:compositor/patch-teardown-m144-r3.py, from a baseline recompiled
byte-identically before patch. Exact files/diffs/all-source hashes retained.
Sixteen inherited project ELFs, kernel, signed drivers, normal initrd and Rust
updater remain M14.3-identical; new plugin is an explicit native exception.
Native GUI/file-grant/private-mode checks, repeated/minimized/near-close/locked
restarts, wrong-password denial/correct unlock, resource budgets, recovery,
signed update/fallback/refusal and independent disk/payload/source audits pass.
No layer-finalization warning in accepted runs; no general leak-free or memory-
safety certification. No new resident daemon. RuntimeDirectoryPreserve=yes and
same-UID/bus policy limits remain. Physical ARM64/current ThinkPad M14 tests,
production trust/QA removal and overall M14 release remain pending. USB unchanged.
No new Windows/macOS/mobile/physical suspend qualification. See M14.4-results.txt
and HD2 releases/M14.4 for verified scope and source/evidence publication.


M14.5 bounded service runtime lifecycle verified in ten QEMU workflows on
x86-64 and ARM64. Canonical HD2 profiles:build/m145-r5-{arm64,amd64} and stages.
Acceptance:evidence/m14.5-r5/verified-results.json. Preserve immutable masters,
case disks, bundles, manifests and original backing paths. R1 QA preflight and
R2/R3/R4 post-unlock input/controller diagnostics remain unaccepted and retained.
The architecture-independent zuno-session-lifecycle0.14.5+qa1 package separates
private protected lock state from disposable compositor runtime. Its active
exited guard has no resident PID. Full stop/failure removes server/app runtime;
explicit compositor restart preserves server runtime. Locked stop and intentional
SIGKILL/manual start retain lock state; unprivileged guard stop is denied and
wrong password fails before correct PAM unlock. All seventeen inherited project
ELFs, M14.4 plugin, kernel, drivers, initrd and updater remain unchanged.
Private-runtime/GUI/restart/resource/update/fallback/refusal and independent
state/GPT/slot/payload/source/package audits pass. Two complete artifact reads,
clean compiler shutdown and container check precede acceptance. No new idle
daemon. Guard lifetime is not full login-manager/PAM-session lifetime compliance;
same-UID/bus limits remain. Production trust/QA removal, overall M14, physical
ARM64/current ThinkPad M14 tests pending. USB unchanged. No new Windows/macOS,
mobile, hardware or physical suspend qualification. See docs/M14.5-results.txt
and HD2 releases/M14.5 for precise scope and publication readback.


M14.6 bounded desktop bus policy verified on x86-64/ARM64 in ten QEMU workflows.
Canonical HD2 profiles:build/m146-r4-{arm64,amd64} and stages. Acceptance:
evidence/m14.6-r4/verified-results.json. Preserve masters, cases, bundles, source,
readbacks and original paths. R1 receive-policy, R2 discovery-path and R3
connection-ownership observer pilots remain unaccepted and retained.
Config-only zuno-session-bus-policy0.14.6+qa3 explicitly allows four standard
notification methods/Peer.Ping and accessibility discovery, refusing extra
controls/monitor/environment/reload/name requests. Existing notification server
connection ownership is retained and reverified, not newly implemented. A small
new C++ QA-only held-connection client is the explicit native exception; all
seventeen inherited ELFs, kernel, drivers, initrd and updater remain M14.5-identical.
No new resident service. Eleven matrices/ABI verify normal access, exact typed
cross-connection ownership denials, and explicit bus-policy refusals through
lifecycle/slot changes. Inherited GUI/runtime/locked kill/PAM/resource/recovery/
update/fallback/signature-refusal workflows and independent disk/component/source
checks pass; two full artifact reads/freeze and clean compiler check precede
acceptance. Same-UID isolation, complete traffic confidentiality, full login
lifetime, production trust/QA removal and overall M14 remain open. Physical ARM64/
current ThinkPad M14 pending; USB unchanged. No new Windows/macOS/mobile/hardware/
physical suspend qualification. See M14.6-results.txt and HD2 releases/M14.6.


M14.7 automated QA payload separation verified on x86-64/ARM64 in fourteen main QEMU
workflows: four ordinary desktop boots plus ten explicit diagnostic workflows.
An additional controlled ARM64 pending/signature-refusal workflow verifies
explicit terminal status after the original caller window; separate external QA
tools only, no product change or additional performance claim.
Canonical HD2 build/m147-r5-{arm64,amd64} and stages; acceptance:
evidence/m14.7-r5/verified-results.json. Preserve every master/case/bundle/source
and original backing path. R1 required test-share mount failed ordinary boot;
R2 harness path mix-up refused before target launch. Both remain unaccepted,
partial artifacts retained. Some R1 build/status records and its runtime-input manifest were overwritten by R2;
original failed-boot serial/controller evidence remains. R3 input-readiness controller pilot remains unaccepted. R4 pending-signature final-status controller gap also remains unaccepted.
R5 requests final status explicitly and reruns fresh cases; R5 is the verified set.
Normal roots omit automated agents, boot-evidence units and seven dedicated QA
ELFs. Eleven retained project ELFs, production policy, kernel, drivers and normal
initrd remain M14.6-identical. Manual hardware diagnostics/keytrace remain.
Normal fstab no longer requires the host QA bundle share. Ordinary normal-initrd
boots with and without zuno.qa=1 exercise desktop/Settings/file grant/save/PAM/
native shutdown without QA shares or observer protocol. Diagnostic-only initrd
appends a conditional hook/ORDER, copies checksum-verified tools to bounded RAM,
unmounts tool share and creates a transient /run observer. Bundle share is an
explicit diagnostic-only mount. Full inherited GUI/lifecycle/bus/ownership/
recovery/update/fallback/signature refusal checks pass. Resource measurements
are instrumented diagnostic results, not ordinary-boot RAM. Root does not grow;
no new product native code or idle daemon. Read-only state/GPT/slot/boot/payload/
absence/component/source checks, reviewed screenshots, two complete artifact
reads/freeze and clean compiler/container verification precede acceptance.
Development trust, synthetic credentials/+qa package labels, uninstrumented
candidate-B qualification, full login lifetime, same-UID/traffic confidentiality
limits and overall M14 production release remain open. Physical ARM64/current
ThinkPad M14 pending; USB unchanged. No new Windows/macOS/mobile/physical suspend
qualification. See docs/M14.7-results.txt and HD2 releases/M14.7.


M14.8 native System snapshots verified on x86-64/ARM64 in fourteen fresh QEMU
workflows. Canonical HD2 build/m148-r1-{arm64,amd64} and matching stages;
evidence/m14.8-r1/verified-results.json. Preserve all masters/cases/backing paths.
C++ Home/F12 System page shows architecture/kernel/version/booted slot, explicit
memory snapshot and last update-request state through the existing Rust controls
broker. No polling/new resident daemon; request state is not restart approval.
Four native ELF paths intentionally changed (three desktop roles and controls),
plus sample copy and two hash manifests. Seven retained project ELFs, kernel,
drivers, updater, normal initrd and existing policies remain M14.7-identical.
Native protocol/UI/error/draft/palette preflights and actual GUI/peer boundaries
pass on both ABIs. Ordinary boots remain independent of test observers/shares;
separate diagnostic regression coverage and bounded external RAM tools retained.
Root/native size, ELF protections, diagnostic RAM/CPU budgets, stopped-disk and
compiled-source audits, reviewed screenshots, full double artifact reads/freeze,
clean compiler shutdown/container check and local publication readback verified.
See docs/M14.8-results.txt and reproduction. Overall M14 production release,
production credentials/trust, uninstrumented candidate-B migration and full login
lifetime remain open. Physical ARM64/current ThinkPad M14 pending; USB unchanged.
No new Windows/macOS/mobile/physical suspend qualification.


M14.9 observer-free candidate boot and persistence verified on x86-64/ARM64.
Canonical HD2 build/m149-r1-{arm64,amd64}/candidate.img and fallback.img;
acceptance evidence/m14.9-r1/verified-results.json. Preserve both linked reboot
chains, full initial clone provenance and all earlier masters/backing paths.
Ten ordinary normal-initrd workflows attach no host shares or observer: healthy
B first/save/cold/recovery-key boots, unhealthy B -> healthy A fallback/save and
A cold reboot per ABI. Actual GUI text reopens, slot/version/request snapshots,
no polling, Settings/window/grant/PAM and native shutdown checks pass.
Candidates were staged during accepted M14.8 diagnostic runs; this closes bounded
observer-free candidate boot/recovery/persistence coverage, not fully ordinary
A-side installation/migration. Only cloned boot/trial configuration and empty
QA mountpoint change before runtime. Initial audit expectation omitted the normal .recent-files metadata created by
native preview. Preserve R1 failed audit/log/exit1; separate R2 recipes validate
its exact bytes/mode/owner and rerun all stopped-disk audits. Runtime profiles
and frozen runtime inputs remain unchanged and accepted; audit-inputs-r2 hashes
the corrected gate. See docs/M14.9-audit-correction.txt.
No product source, root, native executable,
normal initrd, kernel, driver, policy or dependency change. Zero product growth;
no new daemon. System retains its M14.8 development label. Prior native/resource
proofs inherited through exact payload identity, not a new performance benchmark.
Read-only complete user-tree/credential/identity/receipt/GPT/slot/normal-boot
checks, original screenshot review, two complete image reads/freeze and clean
compiler/container check precede acceptance. See docs/M14.9-results.txt and
reproduction; local source/evidence publication releases/M14.9.
Overall production release/trust/credentials/verified boot, full login lifetime,
same-UID/traffic confidentiality and uninstrumented A-side installation remain
open. Physical ARM64/current ThinkPad M14 pending; USB unchanged. No new Windows,
macOS, mobile, hardware/suspend, physical power-loss or speed qualification.


M14.10 private System report export verified on x86-64/ARM64 in sixteen QEMU
workflows. Canonical HD2 build/m1410-r2-{arm64,amd64} and matching stages;
evidence/m14.10-r2/verified-results.json. Preserve all masters, case disks,
normal-plain two-boot persistence chains, tools, bundles and original paths.
R1 cold controller incorrectly expected open count1 after restored state; real
readonly grant produced count2 correctly. Preserve failed R1 profiles/logs. R2
requires restore with no grant plus a fresh count2, and reruns fresh disks;
product source unchanged, no budget raised. Canonical runtime/acceptance is R2.
System Save report [S]/pointer writes whitelisted <=2KiB private text snapshots
in Personal with fixed 001..128 names, no overwrite or symlink following.
Invalid/pending snapshots refuse export; Files draft/location preserved. Real
partial-write failure cleanup, modes/ownership, exact contents/privacy,
exhaustion, keyboard/pointer and cold reopening verified. No new daemon or
dependency. Four native paths change (C++ three roles, Rust profile marker),
sample copy/two hash manifests; seven other project ELFs, kernel, drivers,
normal initrd, updater/security policy unchanged. ARM preflight R1 and fresh
x86 R2 match final source; x86 R1 copied a transient log label and remains an
unaccepted pre-payload preflight, retained with provenance note.
Ordinary boots attach no QA share/observer; separate diagnostic regressions
retain GUI/PAM/endpoint/lifecycle/bus/ownership/recovery/update/fallback/refusal.
Diagnostic resources sampled after export, within fixed budgets; no new clean-
boot RAM or boot-speed/hardware benchmark. Exact stopped-disk/report/recent/
state/GPT/slot/boot/payload/source/ELF checks, reviewed screenshots, two full
artifact reads/freeze, clean compiler/container and local publication verified.
See docs/M14.10-results.txt/reproduction and HD2 releases/M14.10. Physical ARM64/
current ThinkPad M14 pending; USB unchanged. Production trust/credentials/
verified boot/full login lifecycle/ordinary A-side install and general same-UID
isolation remain open. No new Windows/macOS/mobile/physical suspend claim.


M15.1 wallpaper-library feature verified (broader M15.1 UI acceptance pending).
Seven new supplied photos plus three earlier wallpapers; native selectable gallery,
private saved choice, desktop/lock rendering. Two ordinary QEMU cold boots per
architecture, native tests and independent read-only state/component/asset audits
pass. All ten wallpapers/thumbnails total 1,847,719 bytes; existing JPEG runtime
reused. No whole-system memory/CPU measurement or full milestone regression claim.
Feature test profiles on HD2: build/m151-wallpaper-library-v1-{arm64,amd64}.
Evidence: evidence/m15.1-wallpaper-library-v1/verified-results.json. See
docs/M15.1-wallpaper-library-results.txt. Physical ARM64 pending; USB unchanged.


M15.1 input/status feature verified (broader M15.1 acceptance pending).
Top-right Network opens existing controls; Bluetooth is explicitly unconfigured;
Keyboard selects English US / Hindi / Telugu / Tamil / Kannada / Malayalam.
Existing XKB 2.42 layouts, Pango/HarfBuzz and five OFL Noto fonts (764,620 bytes
with notice); no new daemon. Private compositor IPC is restricted to uid996,
whitelists six layouts, persists a private preference, and handles stale sockets.
Real headless Weston protocol/ownership/lifecycle tests and native shaping tests
pass on both ABIs. Six ordinary QEMU boots type/save/reopen exact UTF-8 notes,
select all layouts by mouse/keyboard and verify US lock entry with Indic layout
retained after unlock. Read-only encrypted-state/root/component/source audits
pass; clean compiler shutdown/container check and HD2 local archive are recorded.
Profiles: build/m151-input-v4-{arm64,amd64}. Evidence: evidence/m15.1-input-v1.
See docs/M15.1-input-status-results.txt. No full milestone regression/resource
or Alpha/Beta approval; physical ARM64 pending, current USB unchanged.

M15.1 compact input selection feature is verified on x86-64 and ARM64 QEMU:
evidence/m15.1-input-menu-v1/verified-results.json. Canonical HD2 profiles are
build/m151-compact-v4-arm64 and build/m151-compact-v3-amd64. Product source is
SDK input-menu-v6; roots are byte-verified against compact-v3 on both ABIs.
Four complete feature workflows plus two retained ARM partial controller runs
verify small top-right menu, actual Settings list, editor focus/UTF-8 notes,
layout persistence, private bus boundaries, General/picker and PAM. Evidence
qemu-r6c2 uses controllers v4/v6 with explicit focus waits and persistent counters;
qemu-r6 and earlier compact-v1/v2/v3-arm64 pilots remain retained, unaccepted.
Do not delete or reuse paths. No added daemon/package/font/wallpaper; compressed
root grows 4096 bytes per ABI over previous input feature. Whole-system RAM/CPU/
boot performance not measured here. Broader M15.1/release qualification and
physical ARM64 remain pending; USB unchanged. See compact-input results/reproduction.


M15.1 integrated native desktop qualification verified on x86-64/ARM64 in eighteen
QEMU workflows, including ordinary save/cold/bare-flag and diagnostic regression,
recovery/signed update/fallback/refusal. Canonical HD2 profiles build/m151-r6-*
and matching stages; evidence/m15.1-r6/verified-results.json. Preserve immutable
masters/cases/linked cold boots/bundles/tools and all original paths. Earlier
full R1-R3/R5 and preflight attempts remain rejected/retained; full R4 unstarted.
R5 completed ARM flows but its 800x680 gallery overlap prevented acceptance.
R6 fixes gallery bounds and English Compose. Native raster tests cover 800x680;
actual QEMU gallery/UTF8 checks use supported 1024x768. A retained ARM 800x680
desktop pilot was correctly refused by the existing shell minimum; its failed
status/log/disk remain unchanged. See reproduction followup for queue5/audit3/
acceptance8, skin controller4 and supported-display/pointer2 controllers; original runtime.exit=1 is not
accepted. The initial x86 update controller missed a first absolute-tablet click before
staging. A pointer-priming test correction uses fresh suffixed x86 cases;
no product/payload change. The first fallback retry then exposed an old page
acknowledgement after reboot; ack3 uses a fresh Ctrl+1 acknowledgement for report
reopen and captures failure screenshots. A fresh badboot-r3 completes that path.
All earlier failed aggregate statuses and disks are retained; no OS pointer fix
or physical pointer qualification is claimed from this controller correction.
Final aggregate success is recorded in runtime-r3.exit for each ABI, with
compiler-continuation2.exit for the completed independent audit queue.
Final source preflight R9 both ABIs; test-only F6 assertion now matches the
wallpaper library. No old sources/recipes are repurposed as accepted bytes.
Wallpaper library/fonts/input module and compact menu/actual Settings list
integrated; no new daemon/package. Existing Rust controls/updater/kernel/normal
initrd/drivers/teardown compositor unchanged. Source/config/font/license/asset/
native/payload/user/report/credential/identity/GPT/slot/boot audits, resource
gates, screenshot review, double artifact reads/freeze, clean compiler/container
checks and verified local publication precede acceptance. See M15.1-results.txt
for measurements and exact scope. Physical ARM64/current ThinkPad pending; USB
unchanged. Alpha/Beta/production approval, fresh credentials/trust, full ordinary
A-side installation and full login lifecycle remain open. No new Windows/macOS/
mobile/hardware/suspend qualification.


M15.2 bounded desktop keyboard-navigation follow-up verified on x86-64 and
ARM64 QEMU (six workflows): Shift+Tab reverses the six-language/General cycle;
General has visible2px accent focus. Negative tests fail on exact old headers;
new native/navigation/actual raster/contrast tests pass on both ABIs. Only
keyboard-pane.hpp and Settings Shift-modifier forwarding in session.cpp changed;
no new daemon/package/assets/Rust/module. Native/root sizes unchanged vsM15.1.
Canonical profiles build/m152-r1-{arm64,amd64} and matching stages. Accepted
ordinary case is normal-plain-r2.img with normal-persistence-r2 cold log; diagnostic
user.img separate. First ARM normal-plain.img is a retained inactive-configure
controller pilot, unaccepted. Unused x86 normal-plain.img is not a runtime pass.
Current ordinary controller/qualifier/root queue r2 waits fresh activated1;
independent audit queue r3 selects root auditor r2 (device-node metadata and
exact unchanged-file byte batches/per-file fallback). Current acceptance r2.
Preserve all original identities/backings/source snapshots. Results/proofs in
evidence/m15.2-r1/verified-results.json and docs/M15.2-results.txt. Full stopped
state/root/source/ELF/resource/visual audits and double-read/freeze48artifacts,
clean compiler/container checks passed. Source/evidence publication verified
separately at HD2/releases/M15.2. Physical ARM64/current ThinkPad pending; USB
unchanged. No Alpha/Beta/production, new update/Windows/macOS/mobile/hardware/
boot-speed qualification. All inherited limitations remain; synthetic credentials
and development trust are not production provisioning. No new Compose typing
workflow; its module/maps remain exactly M15.1-qualified.


A1 desktop release admission and ordinary baseline — 19 November 2026
Canonical evidence: evidence/a1-r2/verified-results.json. Current guest payload
remains accepted M15.2; new HD2 build/a1-r2-{arm64,amd64} are frozen ordinary
state copies, not new root builds. Four GUI/cold-persistence workflows passed;
12 host admission tests and three focused ARM cold-start input rechecks passed.
Independent serial/command/controller/PNG/readback-record audit, actual visual
review and accepted-master identity checks passed. No new resident service or
OS bytes; no fresh RAM/boot-speed measurement. Preserve R1 failed cold-input
run, logs/screenshots and build/a1-r1-* separately. Its cause remains unproven;
R2 adds an explicit initial input-response barrier, not an OS input fix. Three
focused rechecks used the original sequence successfully; this does not close
general startup/reliability qualification.
Original roadmap M15 remains deferred mobile experiments; local M15.1/M15.2
are historical desktop labels. Readiness uses A1..A6/B1..B2. Current admission
correctly blocks qemu-alpha (8 core gates incomplete), x86-beta (10), dual-beta
(11). Fixture credentials/trust, full login/session, ordinary install/recovery,
longer soak/accessibility, compatibility scope, supply chain/operator guidance
and hardware/Alpha feedback gates remain. Next bounded scope: docs/A2-plan.txt.
Physical ARM64/current ThinkPad pending; USB unchanged. See A1-results.txt and
Release-Readiness-Checklist.txt. Publication has a separate checksum/member
readback proof at evidence/a1-r2/publication-verification.json when completed.


A2.1 backend checkpoint — 20 November 2026
Native C++ session owner and lifetime contract verified in real-PAM x86-64 and
ARM64 QEMU. Sixteen current test groups per ABI, native before/after regressions,
original-GUI lock/unlock/maximize regression and clean final guest shutdowns.
Helper 22,600 ARM / 18,656 x86 bytes; median PSS 992/1059 KiB; observed idle ticks0.
Diagnostic-only: installed payload unchanged; full A2 remains OPEN. No new initial
login UI, multiuser provisioning, process/grant integration or Alpha/Beta approval.
Canonical evidence/a2.1-r4 (native + ARM + independent audits), a2.1-r6 (final x86);
final build/a21-r6-arm64 and a21-r9-amd64. Preserve ALL build/a21-* and evidence/
a2.1-* pilots/backings/source snapshots, including unclean rejected x86 GUI runs.
Pointer priming corrected in final harness; inherited OS startup observation stays
open. See A2.1-results.txt/reproduction/contract for limits and recovered pilot.
Physical ARM64/current ThinkPad pending; USB unchanged. Next A2 desktop integration
then ordinary lifecycle qualification and A2.4 credentials. Original roadmap M15
mobile remains deferred. Publication HD2/releases/A2.1 has separate readback proof.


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


A3.3.2: bounded isolated trust qualification verified on x86-64 and ARM64 QEMU.
53 native preflight and67 QEMU checks per ABI; no fake positive payload install.
See A3.3.2-results.txt. Full A3.3 remains open: A3.3.3 custody/rotation, T14
integrated worker/concurrency admission and C1/C2 both-slot/install/rescue checks.
Physical ARM64 stays pending; no Alpha/Beta readiness promotion.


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


23 November 2026 — C2 independent install/rescue qualification verified in QEMU.
See docs/C2-results.txt and evidence/c2-r1/verified-results.json. x86-64 and
ARM64 standalone rescue VMs created fresh encrypted installs, passed filesystem
and recovery negative controls, restored a damaged header to a new image with
all non-header bytes preserved, checked identity/account/saved-file persistence,
and cold-booted ordinary slot A and recovered slot B. Full A/B root partitions
match the corrected GPT template and zero-filled slot tails on both architectures.
ARM64 used HVF and x86-64 used TCG. Private credential-bearing test images remain
outside publication; corrected templates/rescue media and reports are on
Macintosh HD2. The C1 paired-template claim remains withdrawn and its old
publication preserved; C2 is the replacement qualification. C3 boot-state
recovery, full A3.2/A3.3, managed custody, physical ARM64/current ThinkPad, and
Alpha/Beta remain open. No USB update. Next: C3.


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

23 November 2026 — C3 bounded recovery checks advanced; milestone remains PARTIAL.
See docs/C3-results.txt and evidence/c3-r1/partial-results.json. On x86-64 and
ARM64 QEMU, missing/malformed boot state and a state with no eligible slot
refused boot. Independent C2 rescue restored the preserved current-layout state;
account identity, shadow record and saved note checks passed. A ordinary boot
selected A and unlocked encrypted state, but did not reach a health-confirmed
desktop. Explicit schema-1 acceptance and unknown-version refusal were verified
on 24 November. C3/A3.2 and Alpha/Beta stay OPEN; physical ARM64 remains pending.


C3 schema boundary (24 November 2026): verified explicit schema-1 acceptance,
versionless legacy compatibility and schema-99 fail-closed refusal on x86-64
q35/TCG and ARM64 virt/HVF QEMU using six isolated private images. New A/B and
installer templates seed STATE_SCHEMA=1; all eight boot-state image generators
were checked. Unknown versions stop before slot selection, passphrase input or
encrypted-root unlock. C3 remains partial: graphical health-confirmed boot after
rescue and final HD2 publication/read-back are open. Physical ARM64 pending. See
C3-schema-r1-results.txt and evidence/c3-r1/schema-r1/verified-results.json.


24 November 2026 — C3 verified in QEMU. Independent rescue restored the
matching boot state on x86-64 and ARM64. Both targets passed the schema checks,
healthy slot A graphical login, recovered-note preview, lock/unlock, logout
cleanup, and clean shutdown. Read-only inspection confirmed A remained good
with the trial bit cleared. See docs/C3-results.txt and the read-back-verified
Macintosh HD2 C3-r3-verified package. Physical ARM64 stays pending.


24 November 2026 — A3.2 engineering acceptance verified in QEMU. The integrated
candidate carries the C3 boot-state guard into the C2-pinned rescue installer.
Fresh install, stale pin and unknown schema refusal, restored desktop login,
clean shutdown and complete installed A/B slot audits passed on both targets.
C1 updater and C2 recovered B evidence carry forward by identical system slots.
See docs/A3.2-Integrated-Results.txt and Macintosh HD2 releases/A3.2-integrated-r1.
Whole-release Alpha/Beta admission remains blocked. Physical ARM64 pending.


24 November 2026 — A3.3 isolated signer convergence verified on both QEMU
architectures. Full signed updates carried the retired update policy to A
and B. Both slots refused the old signer after cold boot and retained
bootable state. The independently booted rescue media passed dedicated
role signing, revocation and provisioning gate checks. See
docs/A3.3-Convergence-Results.txt and HD2 releases/A3.3-convergence-r1.
Managed custody and authenticated CA replacement remain open. Physical ARM64
testing remains pending.


24 November 2026 — A3.3 authenticated CA replacement passed in x86-64 and
ARM64 QEMU. The exercised updater requires an independent bootstrap approval
bound to the exact manifest and policy. A and B installed and cold booted
with the new update authority. The old rescue environment authenticated the
complete replacement media and the independently booted replacement
qualified the new rescue authority and repinned ordinary installer template.
See docs/A3.3-CA-Replacement-Results.txt and HD2 releases/A3.3-ca-replacement-r1.
Managed production custody and physical ARM64 testing remain pending.


24 November 2026 — A3.3 custody roles assigned and offline test recovery
verified. Appaji Ambarisha Darbha holds the signing and backup/recovery roles.
A separate recovery identity restored the isolated signing CA and leaf from
an encrypted backup reread from Macintosh HD2. Three fresh, networkless ARM64
QEMU guests covered role separation, exact recovery, and refusal checks. The
runbook and evidence are in HD2 releases/A3.3-managed-custody-r1. Production
key enrollment and offline media handling remain pending. Physical ARM64
testing remains pending.


24 November 2026 — A3.3 physical backup and offline recovery verified.
Macintosh HD2 was safely ejected, physically disconnected, and remounted.
The original APFS UUID and new USB attachment were verified. The remounted
backup passed SHA-256 read-back and restored fresh test signing keys in an
offline ARM64 QEMU guest. Report and evidence are in HD2
releases/A3.3-physical-custody-r1. Production key enrollment and physical
ARM64 testing remain pending.


24 November 2026 — Managed Alpha offline enrollment kit verified with isolated
keys on x86-64 and ARM64 QEMU. The offline kit and guest evidence are in
HD2 releases/A3.3-alpha-enrollment-kit-r1. Production enrollment awaits
the custodian's public export and manifest digest. Physical ARM64 is pending.


24 November 2026 — Managed Alpha production public authorities verified
on both QEMU architectures against the custodian-supplied manifest digest.
The public pins and evidence are in HD2 releases/A3.3-alpha-production-
enrollment-r1. Fresh managed-media qualification, production backup
commissioning, and physical ARM64 testing remain pending.


24 November 2026 — Managed Alpha production-pin integration passed its
pre-signing boot and refusal checks in slots A/B and rescue on x86-64 and
ARM64 QEMU. Candidate artifacts and verified evidence are on Macintosh HD2.
Signed positive-path checks await offline update and rescue signatures.
Physical ARM64 remains pending.


24 November 2026 — Managed Alpha signed A/B installation and signed rescue
verified in x86-64 and ARM64 QEMU. Both architectures passed A-to-B and
B-to-A production-signed installs, cold boot, stopped disk read-back, and
encrypted virtual-image provisioning from independent rescue. Macintosh
HD2 releases/A3.3-managed-alpha-signed-r1 contains the verified evidence.
Physical ARM64 testing remains pending.


24 November 2026 — Managed Alpha production backup and offline recovery
commissioned with Seagate as the signing drive, ZUNOEVID as encrypted backup,
and LaCie as the separate recovery identity. The digest, six key matches,
and three verified recovery signatures are documented in HD2
releases/A3.3-production-backup-verified-r1. Physical ARM64 remains pending.


24 November 2026 — Managed Alpha 1.3.0 QEMU RC1 package verified on Macintosh
HD2. The exact signed rescue images independently provisioned fresh encrypted
installs, and the installed desktops passed login, note, lock/unlock, logout
cleanup and shutdown on both architectures. The package includes a frozen
unsigned release index, exact-media checksums, package and asset inventories
and an admission report. Seven mandatory qemu-alpha gates remain bounded.
See releases/Managed-Alpha-1.3.0-QEMU-RC1. Physical ARM64 remains pending.

24 November 2026 — Managed Alpha 1.3.0 QEMU RC1 production index verified.
Both QEMU architectures authenticated the detached CMS through the enrolled
production bootstrap chain, refused an altered index, and matched their media
and the shared artifacts to the signed index. The host verified all 33 indexed
artifacts and the archived public signature. The verified report and logs are
on Macintosh HD2 in releases/Managed-Alpha-1.3.0-QEMU-RC1-Signed-Index-Verified.
Seven QEMU Alpha admission gates remain open. Physical ARM64 remains pending.

24 November 2026 — Managed Alpha accounts and session gate advanced.
RC1 accepted a desktop suspend request without locking on both QEMU targets.
Separate corrected roots add a systemd sleep dependency that waits for the
compositor to map its lock screen. x86-64 passed real suspend, wake and PAM.
ARM64 acknowledged the lock on the ordinary sleep path and passed PAM after
the transaction using a QEMU-only test backend. Full ARM64 wake, physical
ARM64 and signed integration remain pending. Evidence is on Macintosh HD2
in releases/Managed-Alpha-1.3.0-QEMU-RC1-Accounts-Session-Gate.

24 November 2026 — Managed Alpha 1.3.1 QEMU RC2 is ready for offline media
signing. Both architectures passed account and session authorization and
the actual suspend dependency refused sleep without lock acknowledgement.
The staged verity manifests and both slots of each rescue template bind the
tested lock fix. Unsigned rescue provisioning refused on both QEMU targets.
The signing packet and verified evidence are on Macintosh HD2 in releases/
Managed-Alpha-1.3.1-QEMU-RC2-Offline-Signing. Positive signed A/B and rescue
qualification, release-index signing, full ARM64 wake and physical ARM64
testing remain pending. The builder supervisor now parses completed serial
status lines containing a carriage return.

25 November 2026 — Managed Alpha RC2 signed A/B and rescue verified on
x86-64 and ARM64 QEMU. Both guests installed the signed bundle from A to B
and from B to A, confirmed each new slot, and retained the saved note.
Signed rescue refused an incorrect pin, provisioned fresh encrypted state,
verified both root slots, and accepted the new recovery key. The signed
manifests say 1.3.1 and the installed roots report 1.3.0. The version
metadata discrepancy, RC2 release index, Alpha admission, and physical ARM64
remain pending. Evidence and exact-media fingerprints are on Macintosh HD2
in releases/Managed-Alpha-1.3.1-QEMU-RC2-Signed-Verified.

25 November 2026 — Managed Alpha RC2 revision 2 corrected the system-version
file to 1.3.1. Both architectures displayed 1.3.1 in ordinary desktop QEMU
boots and reported it in both slots of their rescue templates. The new
verity manifests and rescue pins are in the read-back-verified Macintosh HD2
releases/Managed-Alpha-1.3.1-QEMU-RC2-R2-Offline-Signing kit. Production
signatures, signed RC2 revision 2 A/B and rescue tests, and physical ARM64
remain pending.

25 November 2026 — Managed Alpha RC2 revision 2 production signatures and
signed QEMU workflows passed on x86-64 and ARM64. Both updated slots booted
as 1.3.1 and retained the saved note. Signed rescue refused an incorrect pin,
provisioned encrypted state, verified both 1.3.1 roots, and accepted the
new recovery key. The ARM64 inspection rerun used the same read-only loop
mapping for version and hash checks. Macintosh HD2 contains the report and
logs in releases/Managed-Alpha-1.3.1-QEMU-RC2-R2-Signed-Verified. The release
index, Alpha review, and physical ARM64 remain pending.

25 November 2026 — The RC2 revision 2 release index was frozen and verified
on x86-64 and ARM64 in QEMU with public enrollment and package read-only.
The 54 artifacts include the earlier signed A/B and rescue media and
inventories from both exact roots. The package and separate signing kit
are on Macintosh HD2 under releases/Managed-Alpha-1.3.1-QEMU-RC2-R2 and
releases/Managed-Alpha-1.3.1-QEMU-RC2-R2-Index-Offline-Signing.
Production index signing, signed-index verification, Alpha admission, and
physical ARM64 testing remain pending.

25 November 2026 — Both QEMU architectures authenticated the RC2 revision 2
production CMS, rejected an altered index, and verified their assigned
artifacts. The host verified all 54 indexed files. The read-back-verified
evidence is on Macintosh HD2 in
releases/Managed-Alpha-1.3.1-QEMU-RC2-R2-Signed-Index-Verified.
Alpha admission and physical ARM64 testing remain pending.

25 November 2026 — RC2 revision 2 accounts and session authorization passed
in x86-64 and ARM64 QEMU on the signed candidate roots. The x86-64 retest
passed suspend, wake, unlock and clean shutdown after the QA share was
closed before suspend. The ARM64 guest provided no QMP wake or usable RTC
alarm, so the accounts/session gate remains bounded. The verification
report and updated admission checklist are on Macintosh HD2 under
releases/Managed-Alpha-1.3.1-QEMU-RC2-R2-Accounts-Session-Gate.
Physical ARM64 remains pending.

25 November 2026 — ARM64 RC2 revision 2 passed two real s2idle suspend
and wake cycles in a direct-kernel QEMU fixture using the emulated
PL031 alarm. Both cycles passed lock ordering, RTC wake IRQ, PAM,
and session continuity. The ordinary UEFI QEMU profile still lacks
a verified wake path. The accounts/session gate stays bounded for
that profile. The report and traces are on Macintosh HD2 in
releases/Managed-Alpha-1.3.1-QEMU-RC2-R2-ARM64-Suspend-QEMU.
Physical ARM64 testing remains pending.

25 November 2026 — RC2 revision 2 ARM64 UEFI QEMU now boots through EDK2
and GRUB with a device tree that exposes PL031 to Linux. Four timed RTC
wake cycles passed across two UEFI boots, including post-wake PAM refusal
and unlock. The default ARM64 authorization run passed. The accounts and
session gate passes for QEMU Alpha, with six remaining admission gates.
Physical ARM64 testing remains pending. The verified evidence and default
profile guide are on Macintosh HD2 under
releases/Managed-Alpha-1.3.1-QEMU-RC2-R2-ARM64-UEFI-Wake-Verified.

25 November 2026 — RC2 revision 2 trust and updates passes for QEMU Alpha.
x86-64 and ARM64 updater refusal tests preserved both slots and boot
state. With the current clock, the genuine production bundle verified
in both slots. Both read-only rescue guests refused stale trust and
accepted the production pin after a clean boot with the current clock.
The policy and custody review, logs, and updated checklist are on
Macintosh HD2 in releases/Managed-Alpha-1.3.1-QEMU-RC2-R2-Trust-Updates-Gate.
Five Alpha gates remain open, and physical ARM64 testing remains pending.

25 November 2026 — Managed Alpha 1.3.1 RC2 revision 2 passed installation
and recovery on x86-64 and ARM64 QEMU. Both freshly provisioned encrypted
disks cold-booted with their recovery keys. Both architectures recovered a
partial B write, retried the signed install, fell back from an unreadable B
and rolled back a healthy B to A. Four QEMU Alpha gates remain. Desktop and
accessibility is next. Physical ARM64 remains pending. The report, operator
steps, logs and checklist are in the Installation-Recovery-Gate archive on HD2.

25 November 2026 — RC2 revision 2 failed the desktop and accessibility
gate on x86-64 and ARM64 QEMU. At 2048 × 1536 the signed desktop selected
1× and failed boot health before login. The engineering fix passed
ordinary 1× and 2× profiles on both architectures. Four QEMU Alpha gates
remain open. The next release step is a signed replacement and retest.
Physical ARM64 remains pending. See the desktop and accessibility results
in the [gate report](Managed-Alpha-RC2-R2-Desktop-Accessibility-Results.txt).

25 November 2026 — RC2 revision 3 stages the display fix for Managed Alpha
1.3.1. The unsigned roots passed ordinary 2× desktop boots on x86-64 and
ARM64 QEMU. Both unsigned rescue images refused provisioning. Signed A/B,
rescue and desktop qualification awaits the four revision 3 public CMS
signatures. Physical ARM64 remains pending. See the
[replacement candidate record](Managed-Alpha-RC2-R3-Display-Candidate.txt).

25 November 2026 — Managed Alpha 1.3.1 RC2 revision 3 passed signed A/B
installation, independent signed rescue and the 2× desktop on x86-64
and ARM64 QEMU. Both newly provisioned disks unlocked with their recovery
keys and booted the ordinary 2× greeter. The R3 release index and Alpha
admission remain pending, as does physical ARM64 testing. See the
[signed-media verification report](Managed-Alpha-RC2-R3-Signed-QEMU-Results.txt).
