# Local ZunoOS storage

Read docs/storage.md before starting a builder or creating large test artifacts.
Build outputs, package cache and the compiler workspace use Macintosh HD2 through
verified aliases. The compacted active compiler VM stays on the internal SSD
for build speed, reached through an HD2 work alias. Source, reports and text/screenshot evidence remain internal.
Use scripts/start-storage-builder.py; it validates the configured volume UUID
and mounts the storage/private-key shares at compatible guest paths.

Never create fallback bulk directories on the internal disk when HD2 is absent.
Keep development private keys internal in the configured private directory;
never include private keys in source/evidence archives.

Do not infer that a directory is disposable from names such as desktop-diag or
pilot. Consult milestone reports and preserve source baselines/backing chains.
Archive or migrate with content verification before removing internal copies.
Do not clean another project's files as part of a ZunoOS cleanup.

The user restored `/private/tmp/zuno-desktop-final-usb/ZunoOS_Desktop_Preview_x86-64.img`
on 14 November. Preserve that restored file; its temporary location alone does
not make it disposable. It is the earlier published x86-64 preview, separate
from the removed desktop-diag7 baseline folders.

The verified `build/desktop-diag7-rebuilt-20261114-*` folders are retained
replacement goldens, not disposable tests. Their primary images are read-only.
Do not recreate the deleted historical diag7 path names as aliases to these
new identities: old evidence/overlays require their original backing bytes.
See evidence/rebuild-20261114/verified-results.json for accepted scope.

The accepted M10.2 profiles are `build/m10.2-release-{arm64,amd64}` on HD2.
Preserve these master images, their manifests, verification overlays and backing
chains. `m10.2-preview-*` and `m10.2-final-*` are rejected pilots retained with
their original backing paths; they must not be reported as accepted builds.

The accepted M10.3 masters are `build/m10.3-release-{arm64,amd64}` on HD2.
Preserve their read-only images, metadata, overlays and backing chains.
The nested `pilot-focus` overlays are rejected test-timing pilots, retained
against the same unchanged master bytes; do not report them as accepted runs.


The accepted M10.4 masters are `build/m10.4-fixed-{arm64,amd64}` on HD2.
Preserve read-only masters, manifests, audits, overlays and all backing chains.
`build/m10.4-release-*` are rejected startup-race pilots, retained unchanged.
`build/m10.4-startup-stress-*` contain a deliberate test-only compositor delay;
they are regression fixtures, never normal release masters. The isolated x86-64
audit-export delta and its new backing image must also stay together.


The accepted M10.5 masters are `build/m10.5-release-{arm64,amd64}` on HD2.
Preserve read-only masters, manifests, workflow/evidence overlays, audit images
and isolated audit-export deltas with all original backing paths. These are
QEMU development fixtures, not signed M9 images or physical ARM64 certification.
See evidence/m10.5/verified-results.json for scope and resource observations.

M10.6 initial `build/m10.6-release-{arm64,amd64}` are rejected power-cancellation
pilots, not accepted masters. Preserve their original bytes/backing chains and
`evidence/m10.6-initial-pilot` with its source snapshots and rejection note.
Their VMs were deliberately stopped, so writable pilot overlays may be unclean.
The corrected candidate profiles are `build/m10.6-fixed-{arm64,amd64}`; do not
call them verified unless evidence/m10.6/verified-results.json exists and passes.


The corrected M10.6 fixed profiles are now accepted: see
`evidence/m10.6/verified-results.json`. Preserve their read-only masters,
manifests, workflow/evidence overlays, audit images, isolated export deltas
and backing chains. Initial release-named pilots remain rejected. These are
QEMU diagnostic fixtures, not physical ARM64 certification or signed M9 slots.


Accepted M10.7 masters are `build/m10.7-release-{arm64,amd64}` on HD2; see
`evidence/m10.7/verified-results.json`. Preserve read-only masters/manifests,
normal workflow/evidence overlays, audit images and isolated export deltas with
all backing paths. Each profile's `pilot-observability` subtree contains rejected
partial GUI runs deliberately stopped for a test-checkpoint correction. They
may be unclean and are not accepted state; preserve them and
`evidence/m10.7/pilot-observability` separately. They had no descendants when
moved and retain their original raw master backing paths. Do not treat the
accepted master profiles as rejected because they contain those pilot subtrees.
Physical ARM64 and signed M9 integration remain outside this verification.


Accepted M10.8 masters are `build/m10.8-release-{arm64,amd64}` on HD2; preserve
read-only masters, manifests, normal workflow/evidence overlays, independent
audit images/export deltas and all original backing paths. See
`evidence/m10.8/verified-results.json`. The pre-fix oversized ELF/source build
recipe and log in `evidence/m10.8/linker-padding-before-fix` are rejected size
candidates, not accepted artifacts. ARM64 now explicitly uses 4 KiB maximum ELF
page alignment with separate code for the verified 4 KiB kernel profile. Do not
reuse these binaries on 16/64 KiB kernel profiles without rebuilding alignment
and rerunning verification. Preserve executable/data separation and all fixed
resource gates. Physical ARM64 and signed M9 integration remain unverified here.


Accepted M10.9/M10.10 canonical masters are build/m10.10-release-{arm64,amd64};
see evidence/m10-release/verified-results.json and docs/M10-closure.md for the
bounded full-M10 QEMU closure. Preserve read-only masters, all workflow/security/
display/standard-discovery overlays, audit clones/export deltas and original
backing paths. Rejected startup/render/auth-load and orchestration pilots remain
preserved; do not count them as accepted tests or delete them by name.
Signed accepted native-only fixtures are build/m10-ab2-arm64 and
build/m10-ab4-amd64 (AB3 payloads plus explicit BIOS mounts). Preserve all earlier
AB/AB2/AB3 images, precondition failures, module provenance and their logs.
Current signed fixtures are QEMU-only curated-driver profiles, exclude optional
Wine, use development trust and synthetic session credentials, and are not USB
or production recovery releases. Canonical x86 desktop retains existing Wine;
no fresh Windows-app qualification is implied. Physical ARM64 remains pending;
ThinkPad USB unchanged; ARM64 remains the verified 4 KiB kernel/ELF profile.
The configured compiler-only loop queue tuning is restored before shutdown;
never treat that developer setting as a target OS or physical disk change.

The accepted M11 compatibility candidates are HD2 build/m11-quiet-amd64 and
build/m11-final-arm64. Preserve immutable masters, all retained overlays and
their original absolute backing chains. Translation fixtures are rejected
experiments, not supported/default profiles. Preserve their evidence too.
See docs/M11-results.txt and evidence/m11/verified-results.json for scope.


Accepted M12 Linux 7.3.4 QEMU profiles are build/m12-k734r2-{arm64,amd64}
and matching build/m12-k734r2-stage-* on Macintosh HD2. See
evidence/m12-k734r2/verified-results.json for the bounded native-only scope.
Preserve immutable masters, all case images, header backups, installer-live
overlays and original absolute backing paths. Header backups remain private.
The unaccepted build/m12-k734-* profiles failed RAUC/kernel status compatibility;
all earlier m12/r5-r13 pilots remain unaccepted and retained. Do not relink or
reuse those historical paths for new bytes. The r2 ARM native-ab-control.img is
a rejected pre-boot read-only clone; corrected controls use the separate
native-ab-control-r2.img on both architectures. Preserve both, with the
control-readonly-pilot failure record and resumed queue provenance.
New writable raw test clones must explicitly use mode 0600; never change the golden.
Physical ARM64 and physical M12 ThinkPad installation are pending; USB unchanged.
This profile omits Wine/translation, uses development trust/synthetic credentials
and fixed-command QEMU test agents, and has no Secure Boot/verified-boot claim.
ARM64 remains a 4 KiB kernel/ELF profile; the custom virtual-driver closure and
optional no-BTF filesystem-filter limit are not general hardware/security support.
7.4 release candidates and any future LTS designation are not adopted by this result.


M13 accepted bounded QEMU profiles: build/m13-r20-{arm64,amd64} and their
stage profiles on Macintosh HD2. Preserve frozen bases, runtime images, tools,
readback manifests and all original paths. Signed overrides are
build/m13-gpu-r2-{arm64,amd64} and build/m13-lpc-r3-amd64. M12 roots/vmlinuz
remain byte-identical, but effective drivers, native unit and log/allocator
policies change through the QA initrd. Production system-slot/A-B integration
and module unload/reload remain pending. Acceptance is recorded exclusively in
evidence/m13-final/verified-results.json. Preserve all earlier m13/r2-r19
partial/rejected images and diagnostics; none replaces the final R20 profiles.
R16 failed RAM growth; R17 x86 failed the absolute RAM ceiling; R18/R19 are
diagnostics only. See attempt-index.json and M13-results.txt. Physical ARM64
and new ThinkPad tests remain pending; USB unchanged. Public source/evidence
publication is on HD2 releases/M13. Do not publish private signing keys.


M14.1 accepted bounded QA candidates: build/m14-r5-arm64 and build/m14-r6-amd64 and matching
stages on Macintosh HD2. Preserve all immutable inputs, case disks, readbacks and
original paths. Canonical acceptance: evidence/m14.1-final/verified-results.json;
per-profile results: evidence/m14.1-r5 (ARM) and evidence/m14.1-r6 (x86). Source updates-m14 is the intentional
Rust-updater exception to inherited project ELF identity; fourteen other project
ELFs and vmlinuz remain M12-identical. The qa2 package carries signed M13 modules,
normal-slot initrds and resource policies. Typed Mark confirmation, normal reload,
signed upgrade/fallback and refusal tests pass. x86 qualification defers bulk
verification until runtime completes; high-contention update performance remains
unqualified after a retained install-timeout stress failure. Keep R1-R4 packaging/controller/
health/layout pilots and R5 early linker preflights; none replaces accepted R5
images. The compiler-share recovery and interrupted x86 assembly are separately
retained. Compiler bulk audit extraction uses temporary RAM; persistent bulk
outputs stay on HD2. Production trust/QA-agent removal, physical ARM64 and current
ThinkPad tests remain pending; USB unchanged. Wine/translation remain excluded
from these roots; M11 compatibility profiles are separate. M14 release review
is open. Public local source/packages/reports are in HD2 releases/M14.1.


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


M15.1 wallpaper feature test profiles build/m151-wallpaper-library-v1-{arm64,amd64}
are preserved on HD2 with read-only root/test images. They verify only the
ten-image wallpaper feature, not broader M15.1 acceptance or a release. Preserve
evidence/m15.1-wallpaper-library-v1, SDK v1/v1r2 source/output, the initial rejected
x86 developer-header preflight, and HD2 wallpaper-sources/user-library-v1 originals.
Do not replace earlier m151-r1/r2/r3 paths or call the unstarted full R4 verified.
Physical ARM64 pending; USB unchanged. See M15.1-wallpaper-library-results.txt.


M15.1 input/status feature profiles build/m151-input-v4-{arm64,amd64} are
preserved on HD2 with read-only root/test images. Only this bounded feature is
verified: evidence/m15.1-input-v1/verified-results.json. Preserve all six boot
logs, snapshots, prior SDK v1/v2/v3/v4 sources/output and retained-source-attempts.
R1 is a failed module compile; R2/R3 are earlier preflights; R4 module is exactly
R3 headless-tested bytes, with final UI source separately compiled and checked.
Font license/source hashes are in assets/fonts/indic-v1 and evidence/m15.1-input-v1/opensource.
This is not overall M15.1 acceptance or a production release. Full m151-r4
recipes remain unstarted and predate input/fonts/module integration; update
source provenance, assembly, auditors, controllers and link dependencies before
freezing a new full candidate. Do not launch those stale recipes as accepted.
Physical ARM64 pending; USB unchanged. See M15.1-input-status-results.txt.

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

Full M15.1 R5 is an unaccepted retained layout pilot: eight ARM QEMU flows
completed, x86 native only. At800x680 gallery rows/status/dock overlap; old
Cairo-success-only tests missed geometry. Never mark R5 accepted from its ARM
exit0. Preserve build/m151-r5-*, evidence/m15.1-r5/frozen-source and logs.
R6 is a fresh pending integration candidate with adaptive gallery geometry and
English right-Alt Compose restoration (Indic AltGr retained), new module build
and fresh headless proof. C++ SDK R9, unchanged Rust actual SDK R8 release/tests.
Only evidence/m15.1-r6/verified-results.json can establish acceptance after18
QEMU flows and all audits/resource/readback/shutdown/publication gates. Do not
install old config/desktop/weston.ini template: installed baseline has preferred
mode defaults and compose:ralt and must remain unchanged. Physical ARM64 pending.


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


A1 canonical evidence is evidence/a1-r2/verified-results.json; bulk ordinary
case copies are build/a1-r2-{arm64,amd64}. These keep unchanged M15.2 payloads,
not new root identities. Preserve frozen disks, logs, source and checksums.
R1 build/a1-r1-* and evidence/a1-r1 are unaccepted cold-input timeout fixtures;
retain original paths and failure record. No OS input fix/root cause is claimed.
Focused build/a1-startup-r1-arm64 holds three ordinary cold clones with accepted
bounded input observations, not full desktop/hardware/soak qualification;
evidence/a1-startup-r1/results.json identifies their absolute source and hashes.
Keep all backing inputs. A1 local publication is HD2/releases/A1 with independent
publication-verification.json. Desktop A1..A6/B1..B2 are readiness gates; original
M15 mobile remains deferred. Physical ARM64/current ThinkPad pending, USB unchanged.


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


A2.2 is IN PROGRESS, not accepted. Preserve every build/a22-* and evidence/a2.2-*
pilot and backing path. Current candidate build/a22-r6-* uses native R10 owner/
resource helper with R7 GUI, R4 controls and canonical R9 desktop-runtime.
R4/R5 normal ARM pilots reset after second login; focused session inspection
passed but did not reproduce the full sequence. R9 full diagnostic stopped at
LOGGED_OUT assertion, so it is not a complete pass. R10 adds owner read-end
observability and shutdown-state delegation; both native lifetime units pass.
Only future verified-results evidence can establish A2.2 acceptance. Do not
publish or replace previous accepted M15.2/A2.1 identities based on partial logs.
Physical ARM64 remains pending; USB unchanged. See docs/A2.2-plan.txt.

A2.2 follow-up diagnostic a2.2-normal-diag-r2 confirms compositor SIGSEGV,
then systemd SIGTERM of GUI/owner EOF; this is not an identified GUI crash.
Compositor stack capture a2.2-compositor-diag-r1 is in progress. R6 stays
unaccepted. Trace helpers are QA-only, never ordinary payloads.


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


## Craft Anything project preference

Use the installed Craft Anything skill and tools when inspecting built ZunoOS
executables, libraries, packages or external product references adds useful
evidence. Read /Users/appajiambarishadarbha/.agents/skills/craft-anything/SKILL.md
before its workflow. Use direct repository tools for ordinary source edits.
Keep existing C++/Rust, Debian, HD2 storage and QEMU verification choices.
Do not enable Deep mode, unrestricted execution, paid generation or additional
services automatically. Never include private credentials, keys or encrypted
header backups in investigation memory or published artifacts. Craft inspection
complements runtime tests; static evidence alone does not prove runtime behavior.


A3.2-publish R1/R2 preservation note — 22 November 2026
R1 build/a32pub-r1-* are rejected prepublication pilots: Google Drive upload
staging added extra hardlinks and the product safely refused. Preserve all R1
files/logs/backups and upload aliases; do not unlink them for cleanup. R2 fresh
profiles build/a32pub-r2-* are under test with Drive temporarily quit. Where
published.img and published.img.partial name the same inode, preserve BOTH
names and private header; never boot the ambiguous original or delete an alias.
Do not claim R2 accepted without evidence/a3.2-publish-r2/verified-results.json.
Do not restart cloud syncing over active fixtures/private backups automatically.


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


A3.2-cleanup preservation note — 22 November 2026
Fresh build/a32cleanup-r1-* test both partial-unlink and final cleanup-directory
sync error paths. Preserve unlinkfail.img plus its same-inode .partial alias,
syncfail.img (partial absent), private backups, stages and all earlier fixtures.
Ambiguous originals must not be booted or overwritten. Status is unverified
until evidence/a3.2-cleanup-r1/verified-results.json passes. Attached app/settings
spec is reference only; user explicitly says ignore completed milestone claims
in it. Repository evidence controls status. Do not restart syncing over fixtures.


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


A3.2-ab preservation note — 22 November 2026
Fresh build/a32ab-r1-* contain QA-only roots/bundles and current-account
control/update/badhealth image copies. Preserve all roots, signed bundles, case
images, original A3.2-cleanup source and private backup paths. Test roots add one
fixed-command observer service; shipping/default roots and native ELFs remain
unchanged. badhealth is deliberately signed but invalid for builtin health; never
promote it to a consumer release. Status unverified until evidence/a3.2-ab-r1/
verified-results.json passes. No interruptions/physical tests implied. Do not
restart cloud syncing over fixtures or private backups.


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


A3.2-abcut preservation note — 22 November 2026
Fresh build/a32abcut-r1-* preserve cut.img (0400, never boot/repair), separate
resume.img and journal-view.img with their pre-use hash identities, QA roots and
verified signed v2 bundles. Real VM stop occurs after 16MiB inactive B writes plus
QA fdatasync. Root A unchanged; default shipping unchanged; QA-only library/dropin.
Initial original auditor R1 incorrectly assumed receipt visible with journal replay
disabled; retain failed log/source. Use original auditor R2 and separate analysis
clone ordinary replay only; coordinator final-a32abcut-audits-r2.sh. Runtime R1
results are retained independently. Never replay/repair original to hide audit
failure. Unverified until evidence/a3.2-abcut-r1/verified-results.json passes.
Other interruption timings, production trust and physical ARM64 remain pending;
USB unchanged. Do not restart cloud syncing over private/current fixtures.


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


A3.3.2 isolated trust qualification accepted in its bounded QA scope: see
`evidence/a3.3.2-r1/verified-results.json` and `docs/A3.3.2-results.txt`.
Preserve `build/a332-r1-{arm64,amd64}/root-qa-r3.squashfs` and `trust.img`,
public fixture/policy folders, native binaries and source/log histories.
Earlier root-qa/root-qa-r2, partial runtime/qualified images and failed ARM
qualified run are retained superseded QA fixtures, never accepted masters.
New private qualification PKI is internal only; never export it or enroll it
into shipping roots. Existing development keys remain unchanged. Both ABIs
have53 native preflight and67 QEMU checks,11 actual install refusals each,
then two healthy A boots/GUI/state/slot/GPT audits. Fake positive payloads are
verify-only, never installed. No new shipping service/root or USB update.
This is NOT managed release trust or full A3.3/Alpha/Beta closure. T14 shipping
worker/concurrency trust integration remains open with C1; T15–T18 require
custody/rotation/both-slot/fallback/rescue work. Next A3.3.3. Physical ARM64 pending.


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

C1 integrated engineering candidate accepted: build/c1-r2-{arm64,amd64}.
See evidence/c1-r1/verified-results.json and docs/C1-results.txt. Preserve immutable
ordinary templates/roots/bundles, normal/trust runtime images, QA/private header
and all layout/bounds/UI pilots. Do not ship QA images or private credentials/
LUKS headers. GPT root offsets expand during provisioning: never use fixed template
offsets when patching a provisioned image. Initial ARM fixed-offset QA runtime is
unaccepted. No managed release or full A3.2/A3.3/Alpha/Beta closure. C2 independent
install/rescue and C3 boot-state recovery are next existing work. Physical ARM64
pending; USB unchanged. Signing authority .zuno-custody-private/c1-r1 remains
internal and outside all builder exports; no existing private key use authorized
by this milestone. For q35 coordinate automation, select the absolute USB tablet
with supported QEMU mouse_set and verify query-mice; default PS/2 selection caused
stalled clicks. QMP input-send-event device names a display, not a HID target;
passing the tablet ID caused an unaccepted QEMU control abort. See the corrected
scripts/run-c1-pointer-r2.py and evidence/c1-r1/pointer-conclusion.json. Fresh untrusted construction key is not an admission anchor.

23 November 2026 correction: C1 ordinary paired-template B qualification is
withdrawn; C2 found the template still used a legacy B offset. fresh_gpt does
not resize roots. See docs/C1-Paired-Template-Correction-2026-11-23.txt. Preserve
old C1 artifacts/publication; C2 replacement and ordinary A/B requalification
are pending. Never use fixed offsets for root placement or infer unchanged tail
bytes are valid without auditing them. Physical ARM64 pending; USB unchanged.

23 November 2026 — C2 independent install/rescue and corrected ordinary A/B
qualification PASS in QEMU for x86-64 and ARM64. See docs/C2-results.txt and
evidence/c2-r1/verified-results.json. Both standalone rescue runs used 1 GiB RAM,
no network/host share/compiler/external kernel or initrd, created fresh encrypted
installations, passed frontend/backend filesystem refusals and seven recovery
refusals, refused unsafe outputs, restored only a matching LUKS header into a
new image, checked source/non-header/state hashes, and completed ordinary A and
recovered B desktop cold boots. Full 1 GiB A/B roots and unused tails match the
corrected GPT template on both architectures. Rescue root used 133 MiB; guest
ARM64 rescue sample had 873100 KiB MemAvailable. ARM QEMU used HVF; x86 used TCG.
The x86 rescue-prompt observation was 15.762 seconds under TCG; no comparable
ARM stopwatch or physical performance result. Keep private test images,
credentials and header backups out of HD2 publication. HD2 ownership is disabled,
so credential-bearing test disks remain mode-0600 in local private scratch.
C1 historical publication remains preserved with its paired-template B claim
withdrawn; see the correction addendum. C2 does not close C3 boot-state recovery,
full A3.2/A3.3, managed production custody, current ThinkPad re-test, physical
ARM64, or Alpha/Beta. USB unchanged. Next existing milestone: C3.

## Reporting roadmap progress

At each ZunoOS stage completion, refresh the progress section in
docs/ZunoOS_Implementation_Roadmap.md and show the user the relevant task ID,
what passed on each target, the current count for that scope and what remains.
For the 1.3.19 slot-confirmation work, run
`python3 -B scripts/roadmap_progress.py --write` after the serialized job
finishes. Keep candidate checks distinct from accepted roadmap items and Beta
admission. Preserve the proposal and its original checklist until corresponding
acceptance evidence is available. Extend the tracker for later work rather
than applying the 1.3.19 stage count to another candidate.
