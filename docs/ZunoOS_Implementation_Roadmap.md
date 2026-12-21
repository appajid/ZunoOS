# ZunoOS — Competitive Findings Implementation Checklist & Roadmap

**Document version:** 1.1 · **Prepared:** 18 December 2026 · **Roadmap approval:** 18 December 2026  
**Decision status:** Owner-approved engineering backlog and priorities. Release gates, scope decisions and candidate approvals remain separately required; no release schedule is committed.  
**Suggested repository destination:** `docs/ZunoOS_Implementation_Roadmap.md` in the private engineering tree.  
**Scope:** Consolidates findings from Luma, Wild OS and PureDarwin, and aligns them with existing ZunoOS development and release-readiness evidence.

> Release hold: the public Managed Alpha is for **disposable, offline QEMU virtual machines only**. Do not write its media to a USB drive or physical disk. Do not promote Beta, replace signed roots or publish new assets solely because an item on this roadmap is checked.

## R6 progress · 21 December 2026

- **CORE-06 · Updatable boot integrity** — 2/2 architectures verified in QEMU with throwaway keys. [Results](R6-Boot-Records-Results.md). R5 is superseded and should not be signed. Next: owner enrollment, signed R6 media and the full signed rehearsal.
- **CORE-01 · x86-64 panic** — Probable cause reproduced in the emulator. [Analysis](CORE-01-int3-Panic.md). Open until a KVM run and independent review.
- **CORE-11** — Source is committed again after five weeks. A private backup remote is still needed.

- **22 December** — Update page refreshes itself, rescue can rebuild boot records, and Mousepad works across an R6 update. An `os-release` regression from 1.3.24 was found and fixed. [Follow-up](R6-Boot-Records-Results.md#22-december-follow-up).

No roadmap item is accepted and Beta stays on hold. Physical ARM64 remains pending.

<!-- BEGIN ZUNOOS 1319 PROGRESS -->
## Current progress

**CORE-06 · Signed update, trust and rollback** — In progress · Managed Alpha 1.3.19 R6 enrollment preparation · 2026-12-21 01:05 IST

**A3.3 · 1.3.19 R6 offline enrollment preparation · 4/4 stages**

- [Disposable enrollment and recovery from both encrypted copies](file:///Volumes/Macintosh%20HD2/ZunoOS/build/managed-alpha-1319-r6-custody-01/qualification-39754f8e72be.json)
- [ARM64 QEMU verified the test enrollment and refused six invalid cases](file:///Volumes/Macintosh%20HD2/ZunoOS/build/managed-alpha-1319-r6-custody-01/guest-arm64-1/guest.json)
- [x86-64 QEMU verified the test enrollment and refused six invalid cases](file:///Volumes/Macintosh%20HD2/ZunoOS/build/managed-alpha-1319-r6-custody-01/guest-amd64-1/guest.json)
- [Offline kit verified and R5 readback unchanged](file:///Volumes/Macintosh%20HD2/ZunoOS/build/managed-alpha-1319-r6-custody-01/Results.md)

Disposable test keys only. Owner enrollment, two production backup checks and R6 trust integration are pending. Physical ARM64 remains pending. No release approval.

**CORE-06 · R5 signed release index · 0/4 stages**

Awaiting the public CMS on HD2. The next checks are host verification, ARM64 QEMU, x86-64 QEMU and transcript review. Physical ARM64 remains pending.

**A3.3 · [Encrypted backup verified](file:///Volumes/Macintosh%20HD2/ZunoOS/build/production-backup-recheck-1319-r5-01/USB-verification-165605.json)** — Two reads on ZUNOEVID matched the commissioned digest. The [three signed proofs](file:///Volumes/Macintosh%20HD2/ZunoOS/build/production-backup-recheck-1319-r5-01/verified-public-receipt.json) authenticated the prior recovery receipt. Current private recovery identity unverified.

[LaCie search and backup report](file:///Volumes/Macintosh%20HD2/ZunoOS/build/production-backup-recheck-1319-r5-01/Results.md) — 2/2 drives searched. No recovery identity located. Current offline recovery and physical ARM64 remain pending.

[R5 recheck and recovery status](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/R5-public-signature-recheck-01/Results.md) — Earlier signature and recovery checks. The USB backup was rechecked separately.

**Separate QEMU controls · 2/2** — [ARM64](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotr5negative-arm64-2/verified.json) and [x86-64](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotr5negative-amd64-1/verified.json) rejected missing and previous signatures on R5. The valid and altered pair used R4 only. Signed R5 acceptance is still pending.

[HD2 search](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotr5locate-both-1/search.json) — None of the 16 public CMS files checked verified R5 at 2026-12-20 16:37 IST.

[Host control](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotr5control-both-1/control.json) — The R4 signature verified R4 and was refused for R5. This check does not authenticate R5.

**CORE-06 · 1.3.19 R5 rescue build and signing preparation · 8/8 stages**

- [ARM64 rescue image rebuilt](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotr5make-arm64-1/verified.json)
- [x86-64 rescue image rebuilt](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotr5make-amd64-1/verified.json)
- [ARM64 QEMU fresh install, binding and cold boot](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotr5install-arm64-1/verified.json)
- [x86-64 QEMU fresh install, binding and cold boot](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotr5install-amd64-1/verified.json)
- [R5 package and index prepared](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotr5freeze-both-1/verified.json)
- [ARM64 QEMU package readback](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotr5check-arm64-1/verified.json)
- [x86-64 QEMU package readback](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotr5check-amd64-1/verified.json)
- [Offline signing kit and evidence review](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotr5indexkit-both-1/Verified-results.md)

Verification of the offline R5 signature remains pending. Physical ARM64 remains pending. Private Managed Alpha only.

**CORE-06 · Boot UUID installer fix · 5/5 stages**

- [x86-64 loop partition lookup failure reproduced](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotr4uuidbase-amd64-3/verified.json)
- [Offline builds and regression tests for staged UUID changes](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotr4uuidcompile-both-1/verified.json)
- [ARM64 QEMU UUID stress and fresh installation](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotr4uuidtest-arm64-2/verified.json)
- [x86-64 QEMU UUID stress and fresh installation](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotr4uuidtest-amd64-1/verified.json)
- [Evidence review](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotr4uuidreview-both-1/Verified-results.md)

Both QEMU guests completed 32 UUID cycles, a fresh installation, recovery binding and cold file reopening. Signed replacement media remain pending.

The first patch failed ARM64 provisioning and is excluded. Engineering tests only. Signed R4 remains unchanged. Physical ARM64 pending.

**CORE-06 · Signed 1.3.19 R4 clean-install rehearsal · 6/6 checks verified**

- [ARM64 · 1.3.10 A](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotr4liveclean-arm64-2/verified.json) · Fresh A, recovery record and both previews.
- [x86-64 · 1.3.10 A](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotr4liveclean-amd64-2/verified.json) · Fresh A, recovery record and both previews.
- [ARM64 · 1.3.19 B](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotr4livepicker-arm64-1/verified.json) · Signed picker update, B confirmation and both previews.
- [x86-64 · 1.3.19 B](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotr4livepicker-amd64-1/verified.json) · Signed picker update, B confirmation and both previews.
- [ARM64 · 1.3.10 A](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotr4liverevert-arm64-1/verified.json) · Operator rollback, picker cancel and both previews.
- [x86-64 · 1.3.10 A](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotr4liverevert-amd64-1/verified.json) · Operator rollback, picker cancel and both previews.

[Combined evidence](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotr4livesummary-both-1/Verified-results.md) · Both fresh installations passed operator rollback. [First x86-64 attempt](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotr4liveclean-amd64-1/amd64/install.log) stopped at tune2fs before binding. Installer reliability remains open. [Disposable copy](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotr4liveprobe-amd64-1/verified.json) passed filesystem and UUID checks. Original cause unresolved. Physical ARM64 remains pending. Beta remains on hold.

**CORE-06 · R4 signed release index · 4/4 stages**

- [R4 signature verified on host and R3 signature refused for R4](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotr4replay-both-1/verified.json)
- [ARM64 QEMU accepted the original and refused the altered copy](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotr4cms-arm64-1/verified.json)
- [x86-64 QEMU accepted the original and refused the altered copy](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotr4cms-amd64-1/verified.json)
- [Audit of both transcripts and all eight files](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotr4cmsaudit-both-1/Verified-results.md)

Public CMS SHA-256 `cbc28028c9aeb532e7dc3773ea8d6a9ff5c32749289355aae914380fc6a62e16`


**CORE-06 · R4 package and release index · 4/4 stages**

- [Private package and index assembled](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotr4freeze-both-1/verified.json)
- [ARM64 QEMU readback and two filesystem checks](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotr4check-arm64-1/verified.json)
- [x86-64 QEMU readback and two filesystem checks](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotr4check-amd64-1/verified.json)
- [Offline signing kit and signer refusal checks](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotr4indexkit-both-1/Verified-results.md)

Release index SHA-256 `aef3ce81aa2581cf5647684eb94435a1d497eafca187f2655568308fd8bcd38e`

Private Managed Alpha. These records cover the package before index signing.

**CORE-06 · R4 automatic rollback and desktop retry · 6/6 stages**

- [ARM64](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotr4back-arm64-1/verified.json) · Failed B, automatic A recovery and saved notes.
- [x86-64](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotr4back-amd64-1/verified.json) · Failed B, automatic A recovery and saved notes.
- [Both](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotr4auto-both-1/Verified-results.md) · Recovery audit.
- [ARM64](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotr4retry-arm64-1/verified.json) · Picker retry, B confirmation and two cold boots.
- [x86-64](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotr4retry-amd64-1/verified.json) · Picker retry, B confirmation and two cold boots.
- [Both](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotr4retryaudit-both-1/Verified-results.md) · Retry audit.

QEMU only. Signed rescue templates and signed 1.3.19 updates. Physical ARM64 and Beta admission remain pending.

**CORE-06 · Signed R4 install, integrity, update and rollback · 12/12 stages**

- [Both](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotr4auth-both-1/verified.json) · Rescue signatures verified, swapped and altered pins refused.
- [ARM64](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotr4seal-arm64-1/verified.json) · Sealed rescue verified in guest.
- [x86-64](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotr4seal-amd64-1/verified.json) · Sealed rescue verified in guest.
- [ARM64](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotr4clean-arm64-1/verified.json) · Blank installation, binding and two A boots.
- [x86-64](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotr4clean-amd64-1/verified.json) · Blank installation, binding and two A boots.
- [ARM64](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotr4picker-arm64-1/verified.json) · Desktop update, confirmed B and saved notes.
- [x86-64](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotr4picker-amd64-1/verified.json) · Desktop update, confirmed B and saved notes.
- [ARM64](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotr4integrity-arm64-1/verified.json) · Four pre-mount fault checks.
- [x86-64](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotr4integrity-amd64-1/verified.json) · Four pre-mount fault checks.
- [ARM64](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotr4revert-arm64-1/verified.json) · Rollback, both root hashes and saved notes.
- [x86-64](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotr4revert-amd64-1/verified.json) · Rollback, both root hashes and saved notes.
- [Both](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotr4review-both-1/Verified-results.md) · Evidence review.

Rescue template signatures and the existing signed update have separate coverage. Physical ARM64 pending. Beta on hold.

**CORE-06 · R4 preparation · 9/9 stages**

- [ARM64 loader probe](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotr4probe-arm64-1/verified.json) · Compressed kernel reached verified B on a disposable R3 copy.
- [ARM64](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotr4make-arm64-1/verified.json) · Installer rebuilt · ZUNOBOOT 41723/65536 blocks.
- [x86-64](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotr4make-amd64-1/verified.json) · Installer rebuilt · ZUNOBOOT 39042/65536 blocks.
- [ARM64](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotr4boot-arm64-1/verified.json) · Read-only rescue and old signature refusal.
- [x86-64](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotr4boot-amd64-1/verified.json) · Read-only rescue and old signature refusal.
- [ARM64](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotr4trial-arm64-1/verified.json) · Both slot boots and Files on disposable copies.
- [x86-64](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotr4trial-amd64-1/verified.json) · Both slot boots and Files on disposable copies.
- [ARM64](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotr4fault-arm64-1/verified.json) · Four boot fault checks.
- [x86-64](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotr4fault-amd64-1/verified.json) · Four boot fault checks.
- [Both](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotr4kit-both-1/Verified-results.md) · Offline rescue signing kit and evidence review.

Pre-signing checks used unsigned QEMU installers. Signed testing is tracked separately.

**CORE-06 · R3 SquashFS boot integrity · 6/6 disposable QEMU stages**

- [ARM64](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotr3guardbuild-arm64-2/verified.json) · Guarded boot copy prepared.
- [x86-64](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotr3guardbuild-amd64-1/verified.json) · Guarded boot copy prepared.
- [ARM64](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotr3guardboot-arm64-1/verified.json) · Both slots verified before unlock, both notes reopened.
- [x86-64](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotr3guardboot-amd64-1/verified.json) · Both slots verified before unlock, both notes reopened.
- [ARM64](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotr3guardfault-arm64-1/verified.json) · Damaged root, wrong slot, missing verifier and short read refused.
- [x86-64](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotr3guardfault-amd64-1/verified.json) · Damaged root, wrong slot, missing verifier and short read refused.

[Test report](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotr3guardreview-both-1/Verified-results.md) · 4/4 normal boots and 8/8 fault scenarios passed on the engineering copies. A new signed build and an authenticated boot and update path remain pending. Signed R3 remains unchanged. Physical ARM64 pending. Beta on hold.

**CORE-06 · Signed 1.3.19 R3 offline root inspection · 2/2 architectures**

- [ARM64](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotr3rootcheck-arm64-2/verified.json) · A and B full partition hashes matched. Both boot images lack fsck.squashfs.
- [x86-64](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotr3rootcheck-amd64-1/verified.json) · A and B full partition hashes matched. Both boot images lack fsck.squashfs.

**[Consolidated review](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotr3accept-both-1/Verified-results.md) · 20/20 signed QEMU checks verified** · 10 per architecture. This reviews existing results. It does not grant formal acceptance.

Installed roots skipped 46 SquashFS checks across the reviewed logs. Rescue ext4 checks are separate. Before closing CORE-06, review boot integrity, test low-space refusal and retry, and verify refusal of a revoked test signer using isolated credentials.

**Beta blocked** · [Admission evidence](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotr3accept-both-1/admission.json) · CORE-01 kernel stability, QA-04 independent review, SEC-13 provenance, candidate-wide regression and app coverage, hardware qualification and independent Alpha feedback remain open. Physical ARM64 pending.

**CORE-06 · Signed 1.3.19 R3 invalid and interrupted updates · 4/4 QEMU checks verified**

- [ARM64](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotr3livereject-arm64-2/verified.json) · Five update refusals, staged permissions and valid control.
- [x86-64](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotr3livereject-amd64-1/verified.json) · Five update refusals, staged permissions and valid control.
- [ARM64](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotr3livecut-arm64-1/verified.json) · Partial B, unchanged A, both notes reopened after restart.
- [x86-64](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotr3livecut-amd64-1/verified.json) · Partial B, unchanged A, both notes reopened after restart.

[Combined evidence](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotr3livecontrolaudit-both-1/Verified-results.md) · Reviewed in the R3 assessment above. Physical ARM64 remains pending. Beta remains on hold.

**CORE-06 · Signed 1.3.19 R3 encrypted disk and offline file recovery · 4/4 QEMU checks verified**

- [ARM64](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotr3livedisk-arm64-1/verified.json) · Three refusals, unchanged encrypted partition and both unlock methods on B.
- [x86-64](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotr3livedisk-amd64-1/verified.json) · Three refusals, unchanged encrypted partition and both unlock methods on B.
- [ARM64](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotr3livefiles-arm64-1/verified.json) · Read-only export, protected restore and both notes reopened on A.
- [x86-64](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotr3livefiles-amd64-1/verified.json) · Read-only export, protected restore and both notes reopened on A.

[Combined evidence](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotr3liverestoreaudit-both-2/Verified-results.md) · Tested intact encrypted disks and command-line rescue. Physical ARM64 remains pending. Beta remains on hold.

**CORE-06 · Signed 1.3.19 R3 automatic recovery and picker retry · 4/4 QEMU checks verified**

- [ARM64](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotr3liveback-arm64-1/verified.json) · Failed B, automatic return to A and both notes.
- [x86-64](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotr3liveback-amd64-1/verified.json) · Failed B, automatic return to A and both notes.
[Automatic rollback review](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotr3liveauto-both-1/Verified-results.md)
- [ARM64](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotr3liveretry-arm64-1/verified.json) · One picker retry, confirmed B and both notes on two further boots.
- [x86-64](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotr3liveretry-amd64-1/verified.json) · One picker retry, confirmed B and both notes on two further boots.
[Picker retry review](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotr3liveretryaudit-both-1/Verified-results.md)

Automatic fallback and retry passed on both signed R3 installations. Physical ARM64 remains pending. Beta remains on hold.

**CORE-06 · Signed 1.3.19 R3 clean-install rehearsal · 6/6 checks verified**

- [ARM64 · 1.3.10 A](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotr3liveclean-arm64-1/verified.json) · Fresh A, recovery record and both previews.
- [x86-64 · 1.3.10 A](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotr3liveclean-amd64-1/verified.json) · Fresh A, recovery record and both previews.
- [ARM64 · 1.3.19 B](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotr3livepicker-arm64-1/verified.json) · Signed picker update, B confirmation and both previews.
- [x86-64 · 1.3.19 B](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotr3livepicker-amd64-1/verified.json) · Signed picker update, B confirmation and both previews.
- [ARM64 · 1.3.10 A](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotr3liverevert-arm64-1/verified.json) · Operator rollback, picker cancel and both previews.
- [x86-64 · 1.3.10 A](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotr3liverevert-amd64-1/verified.json) · Operator rollback, picker cancel and both previews.

[Combined evidence](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotr3livesummary-both-1/Verified-results.md) · Both fresh installations passed operator rollback. Physical ARM64 remains pending. Beta remains on hold.

**CORE-06 · 1.3.19 R3 signed index · 2/2 QEMU targets verified**

- [Host control](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotr3replay-both-1/verified.json) · R2 signature accepted for R2 and refused for R3.
- [ARM64](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotr3cms-arm64-1/verified.json) · Enrolled CMS verified, altered index refused and six artifacts read back.
- [x86-64](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotr3cms-amd64-1/verified.json) · Enrolled CMS verified, altered index refused and six artifacts read back.

[Combined review](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotr3cmsaudit-both-1/Verified-results.md) · All eight artifacts covered. Physical ARM64 remains pending. Beta remains on hold.

**CORE-06 · 1.3.19 R3 package · 4/4 stages verified**

- [Freeze eight artifacts and the R3 index](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotr3freeze-both-1/verified.json)
- [ARM64 QEMU readback and both ext4 checks](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotr3check-arm64-1/verified.json)
- [x86-64 QEMU readback and both ext4 checks](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotr3check-amd64-1/verified.json)
- [Offline signing kit and refusal checks](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotr3indexkit-both-1/Verified-results.md)

Release index SHA-256 `f937a6ddadfaa2c6030870fb86c1e68a2597f2ab5ebfa7b84de8c17c7ac70c1e`

The signing packet was verified separately from the signed index. Physical ARM64 remains pending. Beta remains on hold.

**CORE-06 · R3 desktop retry after automatic rollback · 2/2 QEMU targets verified**

- [ARM64](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotr3retry-arm64-1/verified.json) · One picker submission on recovered A. B confirmed 1.3.19 and reopened both notes on two more boots.
- [x86-64](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotr3retry-amd64-1/verified.json) · One picker submission on recovered A. B confirmed 1.3.19 and reopened both notes on two more boots.

[Combined retry review](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotr3retryaudit-both-1/Verified-results.md) · Both slot hashes matched. Physical ARM64 remains pending.

**CORE-06 · R3 automatic rollback · 2/2 QEMU targets verified**

- [ARM64](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotr3back-arm64-2/verified.json) · B failed before confirmation. A recovered automatically, passed a cold boot, refused the invalid update and reopened both notes.
- [x86-64](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotr3back-amd64-1/verified.json) · B failed before confirmation. A recovered automatically, passed a cold boot, refused the invalid update and reopened both notes.

[Combined review](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotr3auto-both-1/Verified-results.md) · Both partition hashes matched on each target.

**CORE-06 · 1.3.19 R3 signed installer checks · 12/12 stages verified**

- Authenticate rescue signatures and reject altered and swapped pins · [Both](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotr3auth-both-1/verified.json)
- Seal fresh media and verify in rescue · [ARM64](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotr3seal-arm64-1/verified.json)
- Seal fresh media and verify in rescue · [x86-64](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotr3seal-amd64-1/verified.json)
- Provision an empty disk and cold boot A · [ARM64](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotr3clean-arm64-1/verified.json)
- Provision an empty disk and cold boot A · [x86-64](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotr3clean-amd64-1/verified.json)
- Measure updater and recover from an interrupted write · [ARM64](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotr3memory-arm64-1/verified.json) · sampled peak 30.98 MiB · hard-limit events 0
- Measure updater and recover from an interrupted write · [x86-64](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotr3memory-amd64-1/verified.json) · sampled peak 31.70 MiB · hard-limit events 0
- Install 1.3.19 via desktop and boot B · [ARM64](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotr3picker-arm64-1/verified.json)
- Install 1.3.19 via desktop and boot B · [x86-64](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotr3picker-amd64-1/verified.json)
- Roll back to A and reopen both notes · [ARM64](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotr3revert-arm64-1/verified.json)
- Roll back to A and reopen both notes · [x86-64](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotr3revert-amd64-1/verified.json)
- Review signed installer evidence · [Both](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotr3review-both-1/Verified-results.md)

Both signed R3 installations completed the full update and recovered from a separate partial write. Neither updater reached the hard limit in the recorded samples. Both desktops confirmed B and returned to A by operator rollback.

The rescue signatures cover the new templates. The original signed 1.3.19 updates are unchanged. Physical ARM64 remains pending.

**CORE-06 · 1.3.19 R3 installer preparation · 6/6 stages verified**

- Authenticate R2 and both tested A roots · [Both](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotr3stage-both-1/verified.json)
- Rebuild the installer template · [ARM64](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotr3make-arm64-2/verified.json)
- Rebuild the installer template · [x86-64](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotr3make-amd64-1/verified.json)
- Boot rescue, inspect A and refuse the old signature · [ARM64](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotr3boot-arm64-1/verified.json)
- Boot rescue, inspect A and refuse the old signature · [x86-64](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotr3boot-amd64-1/verified.json)
- Check the two-file offline rescue signing kit · [Both](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotr3kit-both-1/Verified-results.md)

### Historical R2 evidence and original blocker

**1.3.19 R2 rescue rebuild · 10/10 stages complete.** R2 signed-index checks · 2/2 QEMU targets. Both guests verified the signature and refused an altered index. Signed R2 clean-install rehearsal · 6/6 checks. Automatic rollback and retry · 4/4 checks. Encrypted disk and offline file recovery · 4/4 checks. Physical ARM64 remains pending.

R2 refusal and interrupted update checks · 4/4.

**CORE-06 · Updater memory investigation · 6/6 stages recorded**

- Measure stock slot A · [ARM64 · installed](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotmemprobe-arm64-1/verified.json)
- Measure stock slot A · [x86-64 · installed](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotmemprobe-amd64-1/verified.json)
- Build and unit test both updater binaries · [Both](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotmembuild-both-2/verified.json)
- Exercise replacement updater · [ARM64](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotmemfix-arm64-2/verified.json)
- Exercise replacement updater · [x86-64](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotmemfix-amd64-1/verified.json)
- ARM64 · sampled worker peak 63.98 → 30.88 MiB · hard-limit events 1987 → 0
- x86-64 · sampled worker peak 64.00 → 31.70 MiB · hard-limit events 2050 → 0
- Review evidence and release boundary · [Both](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotmemreview-both-1/Verified-results.md)

The repair is an engineering variant. Signed R2 remains unchanged. See the signed R3 assessment above for follow-up.

**Open updater reliability blocker.** [slotrbcut-arm64-1](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotrbcut-arm64-1/arm64/cut/control.log) lost the updater to memory pressure on 1.3.10 A before the planned interruption. A successful retry is separate evidence.

**CORE-06 · 20/20 signed R2 scenarios demonstrated across attempts. Acceptance blocked by the ARM64 worker failure and pending independent review.**
[Consolidated review and Beta blockers](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotrbaccept-both-1/Verified-results.md) · [Admission decisions](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotrbaccept-both-1/admission.json)

R3 subsequently qualified the repaired starting updater for these workflows. Include revocation and low-space checks, QA-04, SEC-13 and independent review. The earlier x86-64 panic and representative Alpha feedback remain open.

| R2 engineering validation | x86-64 | ARM64 |
|---|---|---|
| Authenticate R1, stage both media sets | [Pass](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotrbstage-both-1/verified.json) | [Pass](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotrbstage-both-1/verified.json) |
| Rebuild rescue with the tested binding tool | [Pass](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotrbmake-amd64-1/verified.json) | [Pass](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotrbmake-arm64-1/verified.json) |
| Cold boot and verify template and signature | [Pass](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotrbboot-amd64-1/verified.json) | [Pass](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotrbboot-arm64-1/verified.json) |
| Repeat binding and test invalid inputs | [Pass](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotrbtest-amd64-1/verified.json) | [Pass](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotrbtest-arm64-1/verified.json) |
| Refuse damaged, missing and incomplete checks and errors | [Pass](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotrbguard-amd64-1/verified.json) | [Pass](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotrbguard-arm64-1/verified.json) |
| Provision a blank disk and boot the exported desktop | [Pass](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotrbinstall-amd64-1/verified.json) | [Pass](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotrbinstall-arm64-1/verified.json) |
| Freeze the R2 manifest and checksums | [Pass](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotrbfreeze-both-1/verified.json) | [Pass](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotrbfreeze-both-1/verified.json) |
| Read back the R2 package and check both filesystems | [Pass](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotrbcheck-amd64-1/verified.json) | [Pass](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotrbcheck-arm64-1/verified.json) |
| Validate the offline signing kit and refusal cases | [Pass](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotrbkit-both-1/verified.json) | [Pass](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotrbkit-both-1/verified.json) |
| Review serialized logs and evidence hashes | [Pass](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotrbreport-both-1/verified.json) | [Pass](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotrbreport-both-1/verified.json) |

[Offline signing instructions](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/Rescue-1.3.19-R2/Index-Offline-Signing/Instructions.txt) · [R2 test report](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotrbreport-both-1/Verified-results.md) · [R1 signature refused on R2 · host control](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotrbreplay-both-1/verified.json) · [R2 signature and tamper test · x86-64](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotrbcms-amd64-1/verified.json) · [R2 signature and tamper test · ARM64](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotrbcms-arm64-1/verified.json) · [R2 signed-index verification report](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/Rescue-1.3.19-R2/Signed-index-verification/Verified-results.md)

| Signed R2 clean-install rehearsal | x86-64 | ARM64 |
|---|---|---|
| Blank install, recovery binding and cold boot on A | [Pass](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotrbclean-amd64-1/verified.json) | [Pass](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotrbclean-arm64-1/verified.json) |
| Desktop picker, signed 1.3.19 on B and saved files | [Pass](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotrbpicker-amd64-1/verified.json) | [Pass](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotrbpicker-arm64-1/verified.json) |
| Operator rollback to A, partition checks and saved files | [Pass](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotrbrevert-amd64-1/verified.json) | [Pass](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotrbrevert-arm64-1/verified.json) |

[Signed R2 clean-install report](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/Rescue-1.3.19-R2/Clean-install/Verified-results.md)

| Signed R2 automatic recovery | x86-64 | ARM64 |
|---|---|---|
| Failed B boot, automatic A recovery and saved files | [Pass](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotrbback-amd64-1/verified.json) | [Pass](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotrbback-arm64-1/verified.json) |
| Desktop retry from A, confirmed B and two cold boots | [Pass](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotrbretry-amd64-1/verified.json) | [Pass](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotrbretry-arm64-1/verified.json) |

[Automatic rollback and retry report](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotrbauto-both-1/Verified-results.md)

| Signed R2 encrypted data recovery | x86-64 | ARM64 |
|---|---|---|
| Wrong passphrase, encrypted partition comparison and recovery login | [Pass](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotrbdisk-amd64-1/verified.json) | [Pass](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotrbdisk-arm64-1/verified.json) |
| Offline restore, file hashes, permissions and cold reopen | [Pass](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotrbfiles-amd64-1/verified.json) | [Pass](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotrbfiles-arm64-1/verified.json) |

[Encrypted disk and offline file recovery report](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotrbrestoreaudit-both-1/Verified-results.md)

| Signed R2 update controls | x86-64 | ARM64 |
|---|---|---|
| Signer, architecture, payload, clock, CRL freshness and file permissions | [Pass](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotrbreject-amd64-1/verified.json) | [Pass](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotrbreject-arm64-1/verified.json) |
| Interrupted write to B, recovery on A and saved files | [Pass](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotrbcut-amd64-1/verified.json) | [Pass](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotrbcut-arm64-2/verified.json) |

### 1.3.19 R1 signed baseline

**11/11 additional CORE-06 stages complete.** Both QEMU guests verified the owner-signed index and refused a changed copy.

| Release checks | x86-64 | ARM64 |
|---|---|---|
| Freeze package and record source hashes | [Pass](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotfreeze-both-1/pending.json) | [Pass](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotfreeze-both-1/pending.json) |
| Independent package and installer filesystem checks | [Pass](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotcheck-amd64-1/verified.json) | [Pass](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotcheck-arm64-1/verified.json) |
| Offline release-index kit and refusal tests | [Pass](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotindex-both-1/receipt.json) | [Pass](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotindex-both-1/receipt.json) |
| Blank encrypted install with test files | [Pass](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotblank-amd64-2/verified.json) | [Pass](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotblank-arm64-3/verified.json) |
| Wrong signer, architecture, corruption and trust policy | [Pass](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotreject-amd64-1/verified.json) | [Pass](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotreject-arm64-2/verified.json) |
| Interrupted update and saved data recovery | [Pass](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotcut-amd64-1/verified.json) | [Pass](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotcut-arm64-1/verified.json) |
| First signed update from A and confirmed B | [Pass](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotfirst-amd64-1/verified.json) | [Pass](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotfirst-arm64-4/verified.json) |
| Failed first B boot and automatic recovery to A | [Pass](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotback-amd64-1/verified.json) | [Pass](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotback-arm64-1/verified.json) |
| Desktop retry and two ordinary B boots | [Pass](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotretry-amd64-1/verified.json) | [Pass](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotretry-arm64-1/verified.json) |
| Offline file restore and recovery unlock | [Pass](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotoffline-amd64-1/verified.json) | [Pass](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotoffline-arm64-2/verified.json) |
| Owner-signed index and altered-index refusal | [Pass](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotcms-amd64-1/verified.json) | [Pass](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotcms-arm64-1/verified.json) |

**Open ARM64 incident.** [First blank install](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotblank-arm64-1/arm64/install.log) stopped at recovery binding after provisioning. Any successful rerun is separate evidence. Intermittent UUID lookup failures were reproduced during partition discovery. The original error did not identify the failing call.

**Recovery binding comparison** · [x86-64](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotprobe-amd64-1/verified.json) · signed tool 30/30 · test build 30/30 · [ARM64](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotprobe-arm64-1/verified.json) · signed tool 23/30 · test build 30/30  
Recovery binding succeeded on a fresh ARM64 install from signed R2. This is one clean run of the replacement installer. The intermittent R1 failure is retained for follow-up.

[Earlier R1 CORE-06 results](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotreview-both-1/Verified-results.md)

**8/8 earlier candidate stages complete.** A stage counts once both QEMU targets pass. The kit, signature and evidence reviews cover both targets together. Links open private records on Macintosh HD2.

| 1.3.19 engineering stage | x86-64 | ARM64 |
|---|---|---|
| Build and verify partitions | [Pass](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotbuild-amd64-1/verified.json) | [Pass](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotbuild-arm64-1/verified.json) |
| Preview boots, load and fallback | [Pass](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotboot-amd64-1/verified.json) | [Pass](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotboot-arm64-1/verified.json) |
| Offline signing kit | [Pass](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotkit-both-1/Verified-results.md) | [Pass](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotkit-both-1/Verified-results.md) |
| Enrolled signatures and signed bundles | [Pass](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotsign-both-1/verified.json) | [Pass](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotsign-both-1/verified.json) |
| Signed desktop update from B to A | [Pass](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotupdate-amd64-1/verified.json) | [Pass](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotupdate-arm64-1/verified.json) |
| Signed boot, cold boot, load and automatic fallback | [Pass](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotlive-amd64-1/verified.json) | [Pass](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotlive-arm64-1/verified.json) |
| Operator rollback and picker check | [Pass](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotrestore-amd64-1/verified.json) | [Pass](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotrestore-arm64-1/verified.json) |
| Consolidated evidence review | [Pass](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotrecord-both-1/Verified-results.md) | [Pass](file:///Volumes/Macintosh%20HD2/ZunoOS/build/slot-confirmation-1319-r1/slotrecord-both-1/Verified-results.md) |

**Roadmap acceptance** — 0/110 primary items checked · 1/377 checklist entries checked, including primary items.  
P0 0/9 · P1 0/58 · P2 0/38 · P3 0/5

The supplied v1.1 records backlog approval. The checklist tracks acceptance of individual items. Earlier engineering work and individual test results are recorded separately. The candidate stage count applies only to this update.

**Beta on hold.** See the release checks above for outstanding evidence. Formal acceptance requires independent review. Kernel stability (CORE-01) and independent Alpha feedback remain open. Physical ARM64 testing is pending.

<!-- END ZUNOOS 1319 PROGRESS -->

## 1. Purpose and strategic decisions

ZunoOS should continue as a desktop-first, lightweight operating system on a minimal Debian/Linux base. Keep first-party production services in Rust and the native desktop in C++/Wayland. Maintain x86-64 and ARM64 as distinct targets. Optional application runtimes must not increase the minimum baseline footprint unnecessarily.

| Reference | Lesson to adapt | Avoid |
|---|---|---|
| Luma | Shared UI/SDK, adaptive layout, app catalogue, Flatpak/portals, atomic delivery and approachable VM tester | Replacing the native ZunoOS desktop or copying its distinctive design; blanket assumption that mobile hardware is qualified |
| Wild OS | Guided Windows migration, compatibility catalogue, privacy controls, recovery, driver/gaming onboarding, optional VM approach | Requiring Windows for all applications, copying its interface, claiming all Windows games/apps work |
| PureDarwin | Mach-O/Cocoa feasibility, driver abstraction, source provenance and reproducible image tooling | Switching ZunoOS to XNU, importing incompatible kernel components, bundling proprietary Apple frameworks |

The roadmap separates reference concepts from actual code reuse. Study upstream and independently design ZunoOS interfaces. Review each imported file, its provenance, license and dependencies before use. The first-party license remains undecided in the project records and must be resolved by the project owner; the public GitHub release repository is not the complete engineering source tree.

## 2. Baseline and evidence boundaries (as reviewed)

| Area | Existing evidence | What remains open |
|---|---|---|
| Public release | Managed Alpha `v1.3.16-managed-alpha.1`: installer provisions 1.3.10 on A; matching signed update installs 1.3.16 on B. Assets and update/template signatures rechecked on 13 December. | Release index lacks a separate signature. No fresh blank-disk test was repeated in that review. Formal integrated Alpha admission and closed Beta on hold. |
| Desktop | M0–M10 and later engineering milestones include native Wayland, typed Rust IPC, Files/Trash, session lock, notifications, compose/scaling and bounded accessibility checks in QEMU. | Latest candidate-wide coverage, full accessibility and multilingual input, multi-display and physical qualification. |
| Updates and storage | Signed A/B update, rollback/retry and encrypted workspace/recovery tests exist within bounded VM scopes. | Full initial 1.3.10 fallback in fresh-workspace rehearsal, trust/revocation, interruption and restore evidence for exact candidate. |
| x86-64 stability | Earlier kernel panic remains open. Later load trials completed without panic but do not establish root cause. Android launch was slow under emulation. | Independent defect resolution, performance and repeated candidate-bound tests. |
| Windows | M7: 7-Zip Wine on x86-64. F12: ARM64 7-Zip on signed 1.3.17 lab parent using FEX+Wine. F14/F15: Notepad++ install/reopen, concurrency and Keep/Delete removal/reinstall on unsigned development derivative. | Full signed lifecycle coverage, broader app/ABI/network testing, per-app security boundaries and physical ARM64. No general MS Office/Adobe claim. |
| Android | Limited Android Notepad install, cold reopen and data persistence on both VM targets in 1.3.16 records. | Launch speed, ARM sidebar issue, supported optional-pack delivery, broader compatibility and full lifecycle. |
| Physical hardware | Earlier ThinkPad partial tests. User desktop (i5-9600K, 16 GB DDR4, RX 590 and UHD 630) is a future candidate. | Current ThinkPad image qualification; separate desktop profile; physical ARM64 pending. No production hardware claim. |
| Measurements | M10 native desktop median idle: ARM64 167.20 MiB, x86-64 224.35 MiB (historical QEMU configurations). F12 optional ARM64 FEX+Wine pack 233.04 MiB and curated workflow with 1 GiB assigned guest RAM. | Compare latest equivalent profiles; do not equate assigned RAM with idle use or compare historical figures against other systems' unrelated measurements. |
| First-party license and distribution | Pinned build inputs and prior inventories; documentation-only public release repository. | Resolve license and complete redistribution/SBOM/third-party source records for exact candidate. |

These are evidence boundaries, not completion percentages. A verified historical prototype does **not** waive candidate-specific testing.

## 3. How to use the checklist

- **P0:** critical release-admission work. The core safety and trust scope takes precedence over feature expansion.
- **P1:** Beta productization and essential desktop/testing functions. Not every P1 is automatically required for B1: freeze the supported B1 scope and defer nonessential unfinished features explicitly.
- **P2:** application, developer, gaming and cross-device ecosystem expansion after stability.
- **P3:** isolated research/feasibility. No compatibility or delivery promise.
- **Baseline labels** identify prior evidence or gaps, not completion. **All primary task checkboxes are initially unchecked** because this document is a proposed implementation/qualification backlog.
- For each work item: assign a responsible owner, choose exact acceptance scope, define test fixtures and budgets, review dependencies, implement, test, attach evidence, review independently and then check the box. Leave earlier historical proofs identified but separate.
- Dependency IDs are interfaces, prerequisite work **or** coordinated counterparts: reciprocal dependencies identify a need to establish a minimal contract first and implement in parallel within one workstream, not a mandatory impossible ordering. Resolve scope before execution. P0 gates may require a thin security/test harness from later user-facing items; do not wait for elaborate UI.
- Record every acceptance result per candidate/architecture with release tag or build identifier, payload digests, environment, supported profile, source revision, test IDs, observed outcome, redacted evidence and reviewer. Mark unsupported work explicitly as **Deferred** with reason, not complete.
- Use statuses: **Not started · In progress · Implemented / unqualified · Verified (scoped) · Blocked · Deferred · Accepted**. An implementation without evidence is not accepted.

## 4. Release sequence and exit gates

| Phase | Primary outcome | Exit gate | Dependencies and scope |
|---|---|---|---|
| 0 — Stabilize current Alpha | Close release blockers; retain current limited tester release unchanged | G0–G2 below | Trust, fresh VM rehearsal, kernel, app/security checks |
| 1 — Beta foundation | Hardware-qualified x86-64 closed-Beta candidate plus essential desktop workflows | G3-x86 | G0–G2, physical x86 build, representative Alpha reports, independent review |
| 1A — ARM64 qualification | Separate ARM64 candidate and explicit supported profiles | G3-arm | G0–G2 plus physical ARM64 and signed app matrix; continue VM-only until pass |
| 2 — Application and desktop ecosystem | Optional app manager, store, SDK, graphics and productivity functionality | G4 per feature | Accepted platform interfaces; feature-specific evidence and licensing |
| 3 — Cross-device and R&D | Connect, adaptive mobile, optional Windows VM, macOS compatibility research | G5 per experiment | Approved R&D scope, separate images, feature/device qualification |

### G0 — Candidate freeze and trust (P0)

- [ ] Freeze exact current candidate or formally select superseding signed installer/update pair; record asset inventory and source revision.
- [ ] Prepare signed release index for offline signing with authorized custody; verify returned CMS and deliberate index alteration refusal on both QEMU profiles.
- [ ] Review signer, time, revocation, architecture, payload and manifest refusal; optional-runtime identity and provenance.
- [ ] Record release ownership, source/license inventory, dependency review and reproducibility evidence.
- [ ] Preserve previous signed releases and private signing material; no authorization implied by this document.

### G1 — Fresh installation and recovery (P0)

- [ ] On fresh blank, disposable x86-64 q35/BIOS and ARM64 virt/UEFI workspaces, provision encrypted storage and user; use actual tester instructions.
- [ ] Authenticate installer; apply matching initial update from desktop; reboot and verify version, slot and exact payload.
- [ ] Inject failed first candidate-slot boot, verify fallback to original slot and saved data; retry and perform two ordinary boots.
- [ ] Interrupt update safely and verify recovery; verify recovery-key unlock, offline restore, user files, storage headroom and rejection of corrupt assets.
- [ ] Preserve logs, read-only independent system/data inspections and candidate-specific proof bindings.

### G2 — Integrated managed Alpha admission (P0)

- [ ] Resolve earlier x86-64 panic through independently reviewed defect evidence before promotion.
- [ ] Bind native session/input/login/logout/lock/authorization, notifications, Files/Trash, accessibility, scaling, multilingual scope, crash cleanup and low-memory workflows to the exact candidate.
- [ ] Re-run baseline Linux (Mousepad), Android Notepad and x86-64 7-Zip workflows with installation, meaningful save/reopen, update/rollback, uninstall/reinstall and Keep/Delete data cases through supported pack delivery.
- [ ] Qualify ARM64 Windows workflows on matching signed candidate if in admitted scope; keep F14/F15 unsigned proofs distinct.
- [ ] Record isolation/refusal, dependency and performance findings; close release blockers, run current admission checker, independent review. No implicit hardware admission.

### G3-x86 — Closed x86-64 Beta

- [ ] Approve separate hardware-specific candidate, supported device list and install/recovery instructions.
- [ ] Qualify ThinkPad 3259T2Q with repeated boot, install, recovery, graphics, input, Wi-Fi, audio, suspend, persistence and update/rollback. Keep untested Ethernet explicitly unclaimed.
- [ ] Collect representative managed-Alpha tester usage, upgrades and recovery results; triage blockers. Absence of reports is not evidence of use.
- [ ] Freeze and document supported Beta features; resolve trust and source obligations; independent admission, release approval and rollback plan.
- [ ] Evaluate desktop RX 590/i5-9600K system only on separately qualified hardware build with approved safe test storage and no modification to existing OS/data.
- [ ] Do not reuse public VM-only Alpha media for physical installation.

### G3-arm — ARM64 physical Beta (independent decision)

- [ ] Define exact target boards/devices, boot firmware, storage/driver configuration and supported page-size/ABI.
- [ ] Qualify physical boot, driver/input/network, lifecycle, recovery and signed native/Android/Windows workflows as offered.
- [ ] Document limitations and obtain independent review. x86-64 admission does not imply ARM64 hardware admission.

### G4 — Addition to released supported features

- [ ] Product scope, source/license, resource budget and security design reviewed.
- [ ] At least one meaningful real-world workflow per proposed supported profile; independent negative cases and update/rollback with retained data.
- [ ] Regression suite passes and support/limitations docs accurate; approved signed release through channel.
- [ ] Unsupported use cases remain labelled unsupported/experimental rather than promised.

### G5 — Experimental technologies

- [ ] Agree research question, isolated lab, expected outputs, stop criteria, license and privacy boundaries.
- [ ] Demonstrate scoped proof with reproducible evidence or document infeasibility.
- [ ] Separate experimental artifacts from trusted release path. Adopt only after G4-like review and project approval.

## 5. Detailed executable backlog

Each ID below is stable and matches the competitive review list. Implementation and acceptance are paired; dependencies reference other IDs.


### 5.1 Core OS and reliability

Preserve the Linux/Debian foundation and harden the existing release process before adding product scope.

- [ ] **CORE-01 — Kernel stability investigation** · **P0**
  - Baseline: Open blocker. Dependencies / coordination: QA-04.
  - [ ] Implement: Reproduce the earlier x86-64 scheduler/page-read panic on disposable overlays; preserve unfiltered kernel traces, symbols, exact configuration and image identity; bisect or isolate cause, review and retest the fix under I/O, memory pressure, Android cold starts and repeated boots.
  - [ ] Verify and retain evidence: Root cause or defensible mitigation independently reviewed; candidate-specific stress and ordinary boot results retained; no promotion while the blocker is unresolved. Lack of a repeat panic alone is not closure.

- [ ] **CORE-02 — Architecture and physical hardware qualification** · **P0**
  - Baseline: Partial historical. Dependencies / coordination: CORE-01, CORE-06, SEC-01, QA-05.
  - [ ] Implement: Build dedicated hardware candidates separately from VM media; qualify Lenovo ThinkPad 3259T2Q first for closed x86-64 Beta; then candidate i5-9600K/RX 590 desktop and supported ARM64 devices as independent tracks.
  - [ ] Verify and retain evidence: Install, boot, update, rollback, recovery, display, input, Wi-Fi, audio, USB, power/suspend and persistence on explicitly named configurations; Ethernet only when tested. x86-64 and ARM64 decisions separate; no public alpha USB flashing.

- [ ] **CORE-03 — Graphical installer** · **P1**
  - Baseline: Partial VM provisioning. Dependencies / coordination: CORE-06, SEC-01, CORE-05.
  - [ ] Implement: Wrap qualified provisioning in a native guided UI for language, architecture, storage, encryption, account and summary; include VM mode, explicit destructive-write confirmation and safe disk selection.
  - [ ] Verify and retain evidence: Fresh blank disposable VM installs work on both guest architectures; wrong/unsupported disk and cancel paths never modify the wrong target; recover interrupted provisioning; physical installer released only after hardware qualification.

- [ ] **CORE-04 — Hardware and driver detection** · **P1**
  - Baseline: Partial. Dependencies / coordination: QA-05, CORE-02.
  - [ ] Implement: Inventory CPU, firmware, storage, GPU, audio, Wi-Fi, Bluetooth, input and available drivers; display actionable unsupported-device status; choose pinned packages without silent unsafe changes.
  - [ ] Verify and retain evidence: Known virtual and approved physical profiles report correct IDs and usable drivers; unsupported or absent devices fail gracefully; offline mode does not claim drivers were fetched.

- [ ] **CORE-05 — Graphical recovery environment** · **P1**
  - Baseline: Partial VM rescue. Dependencies / coordination: CORE-06, SEC-01.
  - [ ] Implement: Build recovery UI around verified rescue, rollback, recovery-key unlock, data export and offline restore; expose diagnostics without exposing secrets.
  - [ ] Verify and retain evidence: Independent boot/rescue on new VM; corrupted system slot, failed initial update, forgotten login vs encrypted-storage recovery and interrupted restore have safe documented outcomes; verify saved-data hashes.

- [ ] **CORE-06 — Signed update, trust and rollback** · **P0**
  - Baseline: Partial verified A/B. Dependencies / coordination: SEC-13, QA-04.
  - [ ] Implement: Freeze approved release assets and build manifests; obtain offline-signed release index; integrate verified picker, signer/payload/hash/clock/revocation/architecture checks, slot-health confirmation, rollback, retry and clear progress.
  - [ ] Verify and retain evidence: Both QEMU profiles: blank 1.3.10 A to matching signed B (or formally superseding pair), altered index refused, wrong signer/arch and corrupted payload refused, initial B failure rolls back to A, retry succeeds, interrupted update preserves data; offline restore tested. Record exact digests, logs and slot state.

- [ ] **CORE-07 — User-facing restore points** · **P1**
  - Baseline: Proposed. Dependencies / coordination: CORE-06, NATIVE-15.
  - [ ] Implement: Define distinction between OS-slot rollback, user-file versioning and full backups. Prototype selective filesystem snapshots with retention, storage quotas and clear restoration choices.
  - [ ] Verify and retain evidence: Restore selected file versions and system version separately; low-space behavior tested; rollback preserves unrelated user data; no assertion that snapshots are backups.

- [ ] **CORE-08 — Low-memory and ZRAM optimization** · **P1**
  - Baseline: Partial measured. Dependencies / coordination: QA-06, APP-05.
  - [ ] Implement: Profile whole-guest and process memory, swap, startup and idle across base and optional runtimes; keep ZRAM bounded and configurable; eliminate unnecessary resident processes; define per-profile budgets before tuning.
  - [ ] Verify and retain evidence: Same-profile A/B performance runs with raw memory and swap data; no OOM, degraded security or data loss in qualified stress workload; regression thresholds reviewed rather than extrapolated from M10.

- [ ] **CORE-09 — Power and battery management** · **P1**
  - Baseline: Partial historical. Dependencies / coordination: CORE-02, CORE-04.
  - [ ] Implement: Integrate battery, AC/thermal profiles, sleep/resume, lid and inactivity actions; coordinate session locks and optional runtime activity.
  - [ ] Verify and retain evidence: Approved laptop test matrix: AC/battery switching, repeated sleep/wake, lock, display, network and application persistence; unsupported sensors accurately reported.

- [ ] **CORE-10 — System diagnostics and repair guidance** · **P1**
  - Baseline: Partial. Dependencies / coordination: NATIVE-02, QA-07, SEC-12.
  - [ ] Implement: Build on-demand health inventory, logs, storage health, slot and runtime status; generate local redacted report; present non-destructive first steps and recovery entry.
  - [ ] Verify and retain evidence: Report includes build/architecture and reproducible failure context; redaction tests exclude private data and credentials; no automatic uploads or destructive repairs.

- [ ] **CORE-11 — Reproducible build and provenance** · **P0**
  - Baseline: Partial pinned builds. Dependencies / coordination: SEC-13, QA-08.
  - [ ] Implement: Pin Debian snapshots, compilers, source revisions and build inputs; produce clean build manifests, SBOM, source/license records and unsigned output digests; characterize legitimate nondeterminism.
  - [ ] Verify and retain evidence: Two independent clean builds per architecture compared; differences documented and explained; claim bit-for-bit reproducibility only with matching outputs; signed payload and input identities independently auditable.

- [ ] **CORE-12 — Secure Boot qualification** · **P1**
  - Baseline: Not qualified. Dependencies / coordination: CORE-02, CORE-06, SEC-01, SEC-13.
  - [ ] Implement: Define supported physical boot chain; evaluate firmware, signing, key enrollment, revocation and recovery without reusing test keys or weakening existing trust.
  - [ ] Verify and retain evidence: Approved hardware verifies authorized boot chain and rejects altered/unauthorized components; recovery and update tested; no production claim until policy and exact profile independent review.


### 5.2 Desktop experience

Use an original Zuno visual language; study Luma’s adaptive components and Wild OS’s discoverable navigation without copying either product’s interface.

- [ ] **UI-01 — ZunoUI shared component library** · **P1**
  - Baseline: Partial native components. Dependencies / coordination: NATIVE-02, UI-12.
  - [ ] Implement: Extract reusable C++ Wayland components, typography, design tokens, control states, accessible semantics, focus and localization contracts; provide a component showcase and versioned API.
  - [ ] Verify and retain evidence: Representative Files, Settings and launcher surfaces consume the same components; visual, input, contrast and accessibility regression checks pass; no browser shell required.

- [ ] **UI-02 — Customizable dock and taskbar** · **P1**
  - Baseline: Partial desktop shell. Dependencies / coordination: UI-01, APP-01.
  - [ ] Implement: Implement pinned/running app identity, ordering, placement, keyboard navigation, status area and persistent preferences; integrate with compositor lifecycle.
  - [ ] Verify and retain evidence: Pin/unpin, reorder, restart, multi-window grouping and removed-app handling verified; settings survive logout and upgrade; no orphan icons.

- [ ] **UI-03 — Application launcher and universal search** · **P1**
  - Baseline: Partial launcher. Dependencies / coordination: APP-01, NATIVE-01, UI-01.
  - [ ] Implement: Add bounded search over apps, settings and permitted file locations; rank exact matches; show runtime/compatibility labels and actionable no-results state.
  - [ ] Verify and retain evidence: Search correctness and keyboard accessibility verified with large catalogues; private files never indexed without authorization; latency budget measured.

- [ ] **UI-04 — Window snapping, tiling and workspaces** · **P1**
  - Baseline: Partial window controls. Dependencies / coordination: UI-01, UI-09.
  - [ ] Implement: Extend existing compositor for restore geometry, snap regions, virtual workspaces, keyboard switching and deterministic focus; account for optional runtime windows.
  - [ ] Verify and retain evidence: Multiple real apps and runtime surfaces snap, switch, close and restore without focus theft, off-screen windows, leaked session state or input loss.

- [ ] **UI-05 — Notification center** · **P1**
  - Baseline: Partial M10. Dependencies / coordination: UI-01, SEC-02.
  - [ ] Implement: Extend bounded native notification protocol with history policy, grouping, dismissal, Do Not Disturb and explicit permission for actionable notifications.
  - [ ] Verify and retain evidence: Replacement, timeouts, lock privacy, dismissal and app identity tested; bounded memory and no markup/action injection; history cleared when policy demands.

- [ ] **UI-06 — Quick settings and control center** · **P1**
  - Baseline: Partial settings. Dependencies / coordination: NATIVE-02, CORE-04, UI-01.
  - [ ] Implement: Create native toggles for network, sound, brightness, power, privacy and supported runtime state routed through typed platform services.
  - [ ] Verify and retain evidence: UI reflects real service state; unavailable hardware disabled with reason; unauthorized or failed requests show clear outcomes; persistence tested.

- [ ] **UI-07 — Theme system** · **P1**
  - Baseline: Partial appearance. Dependencies / coordination: UI-01.
  - [ ] Implement: Provide original light/dark/system preference, accent selection, wallpaper, accessible contrast and live theme notifications.
  - [ ] Verify and retain evidence: All foundational native apps repaint correctly; persisted preference survives boot; text and controls remain legible in supported modes.

- [ ] **UI-08 — Desktop widgets** · **P2**
  - Baseline: Proposed. Dependencies / coordination: UI-01, UI-02, SEC-02.
  - [ ] Implement: Define bounded widget API, resource budgets, allowlisted data providers and placement; start with clock, calendar and system resource readings.
  - [ ] Verify and retain evidence: Widgets do not block shell, leak sensitive data or poll excessively; uninstall removes widget cleanly; safe fallback when provider unavailable.

- [ ] **UI-09 — Multi-monitor support** · **P1**
  - Baseline: Not fully qualified. Dependencies / coordination: CORE-04, UI-01.
  - [ ] Implement: Enumerate outputs, layout and primary display; handle hotplug, per-display geometry, mode selection and app placement.
  - [ ] Verify and retain evidence: Approved two-output profiles tested at mixed resolutions; disconnect/reconnect moves windows into reachable space; no input mismatch or crash.

- [ ] **UI-10 — HiDPI and dynamic scaling** · **P1**
  - Baseline: Partial M10 scaling. Dependencies / coordination: UI-01, UI-09.
  - [ ] Implement: Extend qualified 1x/2x logical modes to native-density rendering and declared scale profiles; expose apply/revert display configuration.
  - [ ] Verify and retain evidence: Text, pointer coordinates, focus and accessibility bounds remain correct across documented scales; unsupported modes rejected; rollback on unusable display.

- [ ] **UI-11 — Touch and gestures** · **P2**
  - Baseline: Proposed. Dependencies / coordination: UI-01, UI-10.
  - [ ] Implement: Add touchscreen input, drag, scrolling, on-screen keyboard hooks and configurable gestures; reserve destructive actions for explicit confirmation.
  - [ ] Verify and retain evidence: Touch and keyboard coexist on qualified device profiles; gesture collision and accidental input tests; suspend/resume retains input.

- [ ] **UI-12 — Multilingual input and accessibility** · **P1**
  - Baseline: Partial M10 AT-SPI/compose. Dependencies / coordination: UI-01.
  - [ ] Implement: Expand Unicode/font fallback, IME, locale, right-to-left layout, accessibility focus and semantic roles using standard interfaces; qualify screen-reader interactions.
  - [ ] Verify and retain evidence: Representative Latin, Indic, CJK and RTL fixtures render/edit correctly; keyboard-only workflow and assistive technology tests; lock hides sensitive contents.

- [ ] **UI-13 — Clipboard history** · **P2**
  - Baseline: Proposed. Dependencies / coordination: SEC-02, UI-05.
  - [ ] Implement: Implement optional local encrypted or session-only clipboard history with item/size limits and sensitive-content exclusion; protect lock session.
  - [ ] Verify and retain evidence: Copy/paste and deletion tested; password fields and private runtime transfers not collected without opt-in; clear history and logout policy work.

- [ ] **UI-14 — Adaptive desktop/tablet/phone layout** · **P2**
  - Baseline: Proposed. Dependencies / coordination: UI-01, UI-10, UI-11.
  - [ ] Implement: Define width-based navigation, flexible panes, touch targets and compact layout contracts; desktop-first and device-neutral.
  - [ ] Verify and retain evidence: Same source adapts across agreed viewport sizes and input modes; no lost functionality or inaccessible controls; actual phone hardware remains separate scope.


### 5.3 Universal application compatibility

Keep translation or container runtimes optional and explicitly qualified. Direct native Linux packages are preferred when appropriate.

- [ ] **APP-01 — Universal application manager** · **P1**
  - Baseline: Partial guided lifecycle. Dependencies / coordination: SEC-02, SEC-10, UI-01.
  - [ ] Implement: Unify verified native, Flatpak, Windows and Android install metadata, launch registration, per-app state, removal choices and runtime dependency ownership; distinguish base from optional packs.
  - [ ] Verify and retain evidence: Install, launch, save/reopen, update, rollback, uninstall Keep/Delete and reinstall tested per qualified runtime; icon state and data hash verified; unsupported types clearly rejected.

- [ ] **APP-02 — Flatpak and Flathub integration** · **P1**
  - Baseline: Assess/new. Dependencies / coordination: APP-01, SEC-02, SEC-10.
  - [ ] Implement: Evaluate Flatpak runtime and portals on minimal root; implement user-approved remote enrollment, signed metadata and scoped access; keep large dependencies optional.
  - [ ] Verify and retain evidence: Representative native Linux app installs, launches, opens a permitted file, upgrades and uninstalls offline/online as applicable; deny unapproved host access; measure footprint.

- [ ] **APP-03 — EXE/MSI recognition and routing** · **P1**
  - Baseline: Partial F12-F15. Dependencies / coordination: APP-01, APP-04, APP-07.
  - [ ] Implement: Recognize executable type, ABI and publisher information; choose Linux alternative, curated Wine route or future VM route; review action before install.
  - [ ] Verify and retain evidence: Pinned known EXE and supported MSI fixtures exercise success/refusal; unknown or incompatible installer never auto-executes; no misleading universal compatibility claim.

- [ ] **APP-04 — Expand Wine compatibility** · **P1**
  - Baseline: Partial M7/F12. Dependencies / coordination: APP-01, APP-14, QA-06.
  - [ ] Implement: Retain working 7-Zip path, expand qualified Windows apps by architecture and dependency; document 32/64-bit, .NET, network, graphics and locale limitations; isolate each workspace.
  - [ ] Verify and retain evidence: Per-app matrix with real UI and file integrity for supported tasks; negative cases and uninstaller recorded; unknown apps unverified; no Microsoft Office/Adobe claims without tests.

- [ ] **APP-05 — FEX ARM64 optimization** · **P1**
  - Baseline: Partial F1-F15. Dependencies / coordination: APP-04, CORE-08, APP-14.
  - [ ] Implement: Preserve optional pinned FEX+Wine pack, improve import verification, ZRAM pressure and per-app prefix sharing/lifecycle safely; qualify on signed candidate.
  - [ ] Verify and retain evidence: ARM64 QEMU: 7-Zip and Notepad++ guided install, concurrent use, cold reopen, rollback and Keep/Delete; confirm runtime integrity, memory and data; physical ARM remains separately unqualified.

- [ ] **APP-06 — 32-bit Windows compatibility** · **P2**
  - Baseline: Not qualified. Dependencies / coordination: APP-04, APP-05.
  - [ ] Implement: Evaluate Wine multilib or appropriate WoW64 pipeline and FEX support, with optional libraries and ABI checks.
  - [ ] Verify and retain evidence: Representative x86 Windows application installs and completes task on declared architecture; measured runtime size and isolation; unsupported combinations rejected.

- [ ] **APP-07 — Windows compatibility database** · **P1**
  - Baseline: Proposed. Dependencies / coordination: APP-03, QA-07.
  - [ ] Implement: Create versioned catalogue keyed by application/version/ABI/runtime/guest/host profile, supported workflows, known problems, evidence and report date; separate curated from community reports.
  - [ ] Verify and retain evidence: 7-Zip/Notepad++ entries reflect exact evidence; incompatible/unknown results are explicit; UI offers alternatives without implying general support.

- [ ] **APP-08 — Optional licensed Windows VM mode** · **P2**
  - Baseline: Proposed. Dependencies / coordination: APP-01, SEC-02, QA-06.
  - [ ] Implement: Evaluate KVM/QEMU/libvirt isolation and licensed Windows acquisition by user; resource checks, explicit opt-in network/device shares, suspend and teardown; avoid shipping Windows images.
  - [ ] Verify and retain evidence: Valid user licensing pathway, actual supported host profile, VM install/start/resume/stop and app data persistence; clear storage/RAM overhead; independent isolation review; no requirement for base OS.

- [ ] **APP-09 — Integrated Windows VM application windows** · **P2**
  - Baseline: Proposed. Dependencies / coordination: APP-08, UI-04.
  - [ ] Implement: Prototype remote-app/window integration with launcher, clipboard and shared folder permission; avoid uncontrolled host filesystem exposure.
  - [ ] Verify and retain evidence: Selected licensed Windows apps appear as independent desktop windows, switch/resize/close correctly; guest crash or disconnect handled; inaccessible files denied.

- [ ] **APP-10 — Improve Android runtime** · **P1**
  - Baseline: Partial Android lab tests. Dependencies / coordination: APP-01, APP-14, CORE-01.
  - [ ] Implement: Evaluate existing pack versus Waydroid/upstream integration, ABI and kernel dependencies; resolve slow startup, ARM sidebar rendering/persistence and resource pressure; separate delivery from base.
  - [ ] Verify and retain evidence: Both QEMU profiles: repeated cold launch, fresh install, save, close, cold reopen, signed update/rollback and clean shutdown; data integrity, runtime resources and test boundaries retained.

- [ ] **APP-11 — Guided APK install and removal** · **P1**
  - Baseline: Partial app workflow. Dependencies / coordination: APP-10, APP-01.
  - [ ] Implement: Implement explicit APK review (identity, permissions, architecture and source), launch icon registration, updates and Keep/Delete behavior.
  - [ ] Verify and retain evidence: Pinned APK installs from Files; wrong ABI/tampered package/denied permission handled; correct app icon and data behavior after reboot, remove and reinstall.

- [ ] **APP-12 — Android notifications and file sharing** · **P2**
  - Baseline: Proposed. Dependencies / coordination: APP-10, UI-05, SEC-02.
  - [ ] Implement: Bridge notifications and user-selected file/document access through explicit permissions and bounded protocols.
  - [ ] Verify and retain evidence: Notifications retain identity and respect lock/DND; read/write grants and revocation tested; no broad host mount; Android data owned separately.

- [ ] **APP-13 — macOS application compatibility research** · **P3**
  - Baseline: Not implemented. Dependencies / coordination: APP-01, SEC-13.
  - [ ] Implement: Investigate PureDarwin/Cocoa/Mach-O and Linux-side compatibility options in a separate R&D environment; review architecture and license boundaries; select small test binary.
  - [ ] Verify and retain evidence: Feasibility report with dependencies, license review, supported binary and measured fidelity; not a kernel migration or general macOS app claim; stop if security or legal boundaries cannot be met.

- [ ] **APP-14 — Application sandboxing and isolation** · **P0**
  - Baseline: Partial isolation proofs. Dependencies / coordination: SEC-02, SEC-13.
  - [ ] Implement: Review native, Wine/FEX and Android identities, filesystem and network namespaces, portal grants, capability boundaries, resource quotas; improve per-app identity where shared Linux UID remains.
  - [ ] Verify and retain evidence: Independent negative tests using synthetic data: cross-app reads/writes, forbidden network, process and device access denied; allowed workflow still works; no assertion of comprehensive hostile-app isolation without review.


### 5.4 Native applications

Extend verified existing components first. Avoid rebuilding capable upstream applications unnecessarily.

- [ ] **NATIVE-01 — Files** · **P1**
  - Baseline: Partial existing. Dependencies / coordination: UI-01, SEC-02.
  - [ ] Implement: Improve file browsing, search, sorting, rename, move/copy, Trash, removable storage and application routing using capability-granted access.
  - [ ] Verify and retain evidence: Data hashes preserved for normal operations; permission refusals and disk-full/cancel handling; Trash restore and cold persistence verified.

- [ ] **NATIVE-02 — System Settings** · **P1**
  - Baseline: Partial existing. Dependencies / coordination: UI-01, CORE-10.
  - [ ] Implement: Expose display, sound, network, privacy, accounts, updates, optional runtimes and recovery via typed Rust services; isolate elevated actions.
  - [ ] Verify and retain evidence: Each visible setting reads back real state; invalid or unauthorized changes refused; persisted preferences and signed update picker continue working.

- [ ] **NATIVE-03 — Terminal** · **P1**
  - Baseline: Assess/new. Dependencies / coordination: SEC-02, UI-01.
  - [ ] Implement: Package a native terminal with standard PTY, shell choice, copy/paste, font scaling and no default privilege escalation.
  - [ ] Verify and retain evidence: Shell launches with user's identity and correct environment; Unicode, resizing, signal handling, copy/paste and accessibility tested.

- [ ] **NATIVE-04 — Text editor** · **P1**
  - Baseline: Partial Mousepad proof. Dependencies / coordination: APP-01, SEC-02.
  - [ ] Implement: Support plain-text editing, explicit file grants, encoding, autosave/recovery policy and optional external editor; keep existing Mousepad lifecycle qualified.
  - [ ] Verify and retain evidence: Edit non-ASCII file, save, cold reopen and verify bytes; cancel unsaved change, recover after controlled crash and preserve data on reinstall.

- [ ] **NATIVE-05 — Calculator** · **P1**
  - Baseline: Assess/new. Dependencies / coordination: UI-01.
  - [ ] Implement: Build lightweight standard calculator with keyboard input, numeric errors and accessible results.
  - [ ] Verify and retain evidence: Known arithmetic, precision boundaries, invalid input and keyboard-only use pass.

- [ ] **NATIVE-06 — Image viewer** · **P1**
  - Baseline: Assess/new. Dependencies / coordination: SEC-02, UI-01.
  - [ ] Implement: Use maintained image decoders; support common formats, zoom, rotate, navigation and metadata policy without unrestricted file access.
  - [ ] Verify and retain evidence: Valid images display correctly; corrupt/oversized input bounded safely and unsupported format explained.

- [ ] **NATIVE-07 — PDF viewer** · **P1**
  - Baseline: Assess/new. Dependencies / coordination: SEC-02, UI-01.
  - [ ] Implement: Integrate maintained PDF engine; local view, search, zoom, keyboard navigation and printing through controlled interfaces.
  - [ ] Verify and retain evidence: Known PDF fixture renders and searches; malformed document rejected safely; no automatic external content or network access.

- [ ] **NATIVE-08 — Archive manager** · **P1**
  - Baseline: Partial archive proof. Dependencies / coordination: APP-01, SEC-02.
  - [ ] Implement: Offer native ZIP/tar browsing, create/extract; check archive member paths, resource limits and overwrite prompts; integrate curated 7-Zip optional route.
  - [ ] Verify and retain evidence: Round-trip hashes equal input; path traversal, symlink and archive-size abuse refused; partial extraction cleanup tested.

- [ ] **NATIVE-09 — System monitor** · **P1**
  - Baseline: Partial diagnostics. Dependencies / coordination: CORE-10, UI-01.
  - [ ] Implement: Present CPU, memory, swap, disk, network, processes and optional runtime status with low-overhead sampling; privileged actions authorized.
  - [ ] Verify and retain evidence: Measurements reconcile with system telemetry; process list/access rules correct; idle overhead recorded; no unrelated process termination.

- [ ] **NATIVE-10 — Screenshot and screen recording** · **P1**
  - Baseline: Assess/new. Dependencies / coordination: SEC-02, UI-09.
  - [ ] Implement: Use compositor-approved screenshot/recording portal, selection, output and privacy indicator; protect locked screens.
  - [ ] Verify and retain evidence: Selected display/window captures correct pixels; cancel/revoke works, lock and sensitive protected content remain protected; no silent screen capture.

- [ ] **NATIVE-11 — Media player** · **P2**
  - Baseline: Assess/new. Dependencies / coordination: SEC-02, UI-01.
  - [ ] Implement: Integrate maintained audio/video framework; basic playback, controls, subtitle support and codec disclosures.
  - [ ] Verify and retain evidence: Representative supported local media fixtures play/seek; errors and missing codecs handled; no unsupported codec redistribution.

- [ ] **NATIVE-12 — Disk utility** · **P2**
  - Baseline: Proposed. Dependencies / coordination: CORE-05, SEC-01.
  - [ ] Implement: Read-only disk information first; gate format, mount and repair behind identity, target and data-loss confirmation; separate from public Alpha.
  - [ ] Verify and retain evidence: Disposable disks only: correct target selection, cancellation, read-only inspection and recoverable failure; protected system/host targets refused.

- [ ] **NATIVE-13 — Calendar and contacts** · **P2**
  - Baseline: Assess/new. Dependencies / coordination: SEC-02, SYNC-05.
  - [ ] Implement: Design local-first storage, import/export, search and notifications; optional standards-based sync later.
  - [ ] Verify and retain evidence: ICS/vCard fixture round-trip and timezone handling; local data preserved, permissions enforced; offline use works.

- [ ] **NATIVE-14 — Mail** · **P2**
  - Baseline: Assess/new. Dependencies / coordination: SEC-02, NATIVE-13.
  - [ ] Implement: Assess maintained mail client integration; account setup, TLS, credentials, attachments and local cache/privacy policy.
  - [ ] Verify and retain evidence: Test accounts only: send/receive, offline state, cancellation, attachment handling and credential redaction; no plaintext credential storage.

- [ ] **NATIVE-15 — Backup and restore** · **P1**
  - Baseline: Partial recovery proof. Dependencies / coordination: CORE-05, SEC-01.
  - [ ] Implement: Implement explicit backups separate from snapshots, encrypted storage options, backup verification, retention and restore preview.
  - [ ] Verify and retain evidence: Cold restore on clean disposable workspace verifies exact selected data; wrong credential, corrupted backup and insufficient space handled; documented custody.

- [ ] **NATIVE-16 — GenOffice integration** · **P2**
  - Baseline: Deferred. Dependencies / coordination: APP-01, DEV-02, CORE-01.
  - [ ] Implement: Keep GenOffice deferred until platform foundation and application APIs are stable; agree document compatibility, packaging and data security scope before integration. AbiWord remains excluded.
  - [ ] Verify and retain evidence: Approved later decision; representative document save/export/reopen with data preservation and performance measurements; no premature Beta scope expansion.


### 5.5 Application store and developer ecosystem

Study Luma’s publication and toolkit conventions; use open distribution standards rather than a closed mandatory store.

- [ ] **STORE-01 — Graphical Zuno Store** · **P1**
  - Baseline: Proposed. Dependencies / coordination: APP-01, APP-02, UI-01.
  - [ ] Implement: Build catalogue browse/search, detail pages, runtime requirements, licenses, screenshots and installed status; local-first support for curated offline catalogue.
  - [ ] Verify and retain evidence: Catalogue loads, filters and installs verified packages; offline/error states clear; no account requirement for basic local management.

- [ ] **STORE-02 — Multi-runtime catalogue** · **P2**
  - Baseline: Proposed. Dependencies / coordination: STORE-01, APP-07, APP-11.
  - [ ] Implement: Unify native Linux, curated Windows and Android listings without implying same compatibility; show sources, version, ABI and installation path.
  - [ ] Verify and retain evidence: Search returns suitable variants by host/profile; unavailable runtimes require explicit consent; unknown apps distinguished from verified ones.

- [ ] **STORE-03 — Installation and updates** · **P1**
  - Baseline: Partial lifecycle. Dependencies / coordination: APP-01, SEC-10, STORE-01.
  - [ ] Implement: Provide install progress, cancellation, verification, dependency handling, queued updates and safe removal.
  - [ ] Verify and retain evidence: Interrupted download/install resumes or cleans safely; altered packages refused; installed state matches actual payload; uninstall data choice honored.

- [ ] **STORE-04 — Verified publishers** · **P2**
  - Baseline: Proposed. Dependencies / coordination: STORE-03, DEV-05.
  - [ ] Implement: Define publisher identity proof, signing authority, review/revocation process and transparent distinction between verified identity and app quality.
  - [ ] Verify and retain evidence: Synthetic publisher profiles show correct trust; revoked/changed publisher refused; account and moderation policy documented.

- [ ] **STORE-05 — Compatibility badges** · **P1**
  - Baseline: Proposed. Dependencies / coordination: APP-07, STORE-01.
  - [ ] Implement: Display tested version/runtime/profile and level: verified workflow, reported, unsupported, unknown; include evidence date and limitations.
  - [ ] Verify and retain evidence: Known F12/F15 records appear at correct scope; stale or incompatible records not promoted; users can inspect provenance.

- [ ] **STORE-06 — Application permission disclosures** · **P1**
  - Baseline: Proposed. Dependencies / coordination: SEC-02, STORE-03.
  - [ ] Implement: Show required/optional file, network, camera/mic, device and background permissions before install and on permission changes.
  - [ ] Verify and retain evidence: Granted permissions match policy; deny optional requests, revoke access, and show expanded permissions on upgrade; no silent privilege increase.

- [ ] **STORE-07 — Reviews and bug reporting** · **P2**
  - Baseline: Proposed. Dependencies / coordination: QA-07, STORE-04.
  - [ ] Implement: Provide moderated feedback, compatibility reports and private/redacted issue submission; avoid collecting sensitive data by default.
  - [ ] Verify and retain evidence: Report shows exact app/OS build; moderation and report removal work; secrets and logs not published automatically.

- [ ] **DEV-01 — ZunoOS SDK** · **P2**
  - Baseline: Proposed. Dependencies / coordination: UI-01, DEV-02.
  - [ ] Implement: Publish versioned development headers/toolchain, sample applications, templates, runtime profiles and test fixtures; separate dev components from lightweight base.
  - [ ] Verify and retain evidence: Clean developer environment builds/runs a sample on both declared architectures; SDK version compatibility and dependency inventory documented.

- [ ] **DEV-02 — Native application API** · **P2**
  - Baseline: Partial typed IPC. Dependencies / coordination: UI-01, SEC-02, APP-01.
  - [ ] Implement: Version typed Rust platform IPC and C++ UI interfaces for file grants, settings, lifecycle, accessibility and notifications; define errors and backward compatibility.
  - [ ] Verify and retain evidence: Sample client uses approved API without elevated privileges; ABI/API contract tests reject unsupported requests and cover upgrades.

- [ ] **DEV-03 — Developer CLI** · **P2**
  - Baseline: Partial Rust host tool. Dependencies / coordination: DEV-01, DEV-02.
  - [ ] Implement: Extend existing tooling for create/build/test/inspect/package with explicit supported architectures and reproducible output metadata.
  - [ ] Verify and retain evidence: Fresh sample lifecycle runs with published commands; bad inputs refused; no signing keys or host dependencies exposed in output.

- [ ] **DEV-04 — Developer documentation** · **P2**
  - Baseline: Proposed. Dependencies / coordination: DEV-01, DEV-03.
  - [ ] Implement: Write setup, UI patterns, accessibility, permissions, packaging, integration and submission guides; state ABI and support boundaries.
  - [ ] Verify and retain evidence: Independent developer completes sample without unpublished instructions; docs versioned with SDK and examples pass CI.

- [ ] **DEV-05 — App packaging and signing tools** · **P2**
  - Baseline: Partial OS signing. Dependencies / coordination: SEC-10, DEV-03.
  - [ ] Implement: Define app manifests, package identity, dependency and permissions metadata; app signing/revocation separate from OS root trust.
  - [ ] Verify and retain evidence: Signed sample package verifies; wrong signer, manifest or payload changes refused; private keys never embedded; traceable source record.

- [ ] **DEV-06 — Developer publishing portal** · **P2**
  - Baseline: Proposed. Dependencies / coordination: DEV-05, STORE-04, STORE-06.
  - [ ] Implement: Design submission, review, status, release and revocation pipeline; keep out of core OS critical path.
  - [ ] Verify and retain evidence: Submit synthetic test app, review, publish, update and revoke; audit logs and moderation/privacy rules documented.


### 5.6 Security and privacy

Security gates require both positive permitted behavior and negative refusal evidence. No broad privacy or hostile-app containment claims from a single fixture.

- [ ] **SEC-01 — Disk encryption and recovery** · **P0**
  - Baseline: Partial encrypted provisioning. Dependencies / coordination: CORE-06, QA-04.
  - [ ] Implement: Qualify encrypted new workspaces, initial provisioning, key handling, recovery-key unlock and offline restore; document user vs system trust boundaries.
  - [ ] Verify and retain evidence: Both QEMU profiles, fresh install/update/rollback and read-only rescue; wrong key denied; exact data recovered; no credentials, recovery headers or private keys in reports.

- [ ] **SEC-02 — Application permission manager** · **P1**
  - Baseline: Partial platform capabilities. Dependencies / coordination: APP-14, DEV-02.
  - [ ] Implement: Define minimal capability and portal policy for files, network, camera/mic, clipboard, USB and background work; user-managed grant and revoke.
  - [ ] Verify and retain evidence: Per-app positive and negative matrix verifies denied access is not merely hidden in UI; revocation takes effect; no global bypass.

- [ ] **SEC-03 — Firewall settings** · **P1**
  - Baseline: Assess/new. Dependencies / coordination: NATIVE-02, SEC-02.
  - [ ] Implement: Provide simple inbound/outbound policy UI and state readback, secure defaults, reset and documented exceptions.
  - [ ] Verify and retain evidence: Test isolated network profiles and refusal paths; invalid policy cannot lock out required recovery; offline guest remains offline.

- [ ] **SEC-04 — USB authorization** · **P1**
  - Baseline: Proposed. Dependencies / coordination: CORE-04, SEC-02.
  - [ ] Implement: Authorize new USB device classes and users explicitly, avoid blanket passthrough to runtimes; distinguish essential input and removable storage.
  - [ ] Verify and retain evidence: Approved USB peripherals work, unknown device denied per policy; grant/revoke and replug tested; no real disk modified in QEMU-only Alpha.

- [ ] **SEC-05 — Camera and microphone indicators** · **P1**
  - Baseline: Proposed. Dependencies / coordination: SEC-02, UI-05.
  - [ ] Implement: Expose actual device capture state and app identity, with accessible indicator and quick revoke; include optional runtimes.
  - [ ] Verify and retain evidence: Allowed capture shows accurate indicator; stop/revoke clears it; denied capture remains blocked; multiple apps and lock state tested.

- [ ] **SEC-06 — TPM integration** · **P2**
  - Baseline: Proposed. Dependencies / coordination: SEC-01, CORE-12, CORE-02.
  - [ ] Implement: Evaluate optional measured unlock/sealed key workflows and user recovery with TPM independent of availability; plan migration between devices.
  - [ ] Verify and retain evidence: Qualified TPM profile accepts intended state and rejects changed/unapproved state; recovery path verified; no lockout without recovery.

- [ ] **SEC-07 — Biometric authentication** · **P2**
  - Baseline: Proposed. Dependencies / coordination: CORE-04, SEC-01.
  - [ ] Implement: Evaluate supported fingerprint integration for session/authorized actions with password fallback; no biometric requirement.
  - [ ] Verify and retain evidence: Enrollment, success, failure, revoke and fallback tested on qualified hardware; private templates not exposed; do not equate biometric login with disk encryption.

- [ ] **SEC-08 — Security-key authentication** · **P2**
  - Baseline: Proposed. Dependencies / coordination: SEC-01, SEC-02.
  - [ ] Implement: Integrate optional supported hardware security keys for declared authentication scope with recovery and removal.
  - [ ] Verify and retain evidence: Enroll/use/revoke on approved profile, missing key fallback and malicious key refusal tested.

- [ ] **SEC-09 — Per-app network controls** · **P1**
  - Baseline: Partial private runtime network. Dependencies / coordination: APP-14, SEC-02.
  - [ ] Implement: Expose explicit default-deny or declared policies per runtime/application; isolate VM networks and share only approved routes.
  - [ ] Verify and retain evidence: Synthetic services show permitted and blocked traffic; changed policy readback matches real behavior; no network enabled automatically on current Alpha.

- [ ] **SEC-10 — Signed application packages** · **P1**
  - Baseline: Partial pinned runtime integrity. Dependencies / coordination: SEC-13, APP-01.
  - [ ] Implement: Separate package identity, manifest and signature policy from OS update trust; verify optional pack hash/signature and stage atomically.
  - [ ] Verify and retain evidence: Expected package accepted; altered bytes, wrong arch/signer and revoked package refused; rollback leaves base and prior app state intact.

- [ ] **SEC-11 — Vulnerability and dependency monitoring** · **P0**
  - Baseline: Assess/new. Dependencies / coordination: CORE-11, SEC-13.
  - [ ] Implement: Track Debian packages and first-party dependencies, upstream security updates, known exposures and exceptions; define triage, patch and rollback ownership.
  - [ ] Verify and retain evidence: Candidate SBOM reconciled with actual root and optional packs; critical findings reviewed with mitigation/closure evidence; alerts do not imply automatic install.

- [ ] **SEC-12 — Opt-in diagnostic reporting** · **P1**
  - Baseline: Partial diagnostic guidance. Dependencies / coordination: CORE-10, QA-07.
  - [ ] Implement: Generate local preview and redaction then explicit user consent for sending; document destination, retention and no-account/offline alternatives.
  - [ ] Verify and retain evidence: Synthetic secrets removed, user can decline and delete local report; no hidden telemetry; report has useful architecture/build and reproduction context.

- [ ] **SEC-13 — Source, provenance and license inventory** · **P0**
  - Baseline: License decision open. Dependencies / coordination: CORE-11.
  - [ ] Implement: Choose first-party licensing with project owner; inventory source, patches, package licenses, redistribution obligations, optional packs, notices and build dependencies; separate research from imported code.
  - [ ] Verify and retain evidence: Every shipped item traced to reviewed license/source and required notices/offer; no use of unreviewed third-party code or proprietary Windows/macOS assets; sign-off before publishing.


### 5.7 Gaming and graphics

Prioritize standard Linux graphics qualification. Gaming and GPU passthrough remain optional expansions rather than Alpha blockers.

- [ ] **GAME-01 — GPU driver manager** · **P1**
  - Baseline: Partial graphics. Dependencies / coordination: CORE-04, CORE-02.
  - [ ] Implement: Display actual Intel/AMD/NVIDIA hardware and supported pinned driver choices; choose safe defaults, optional packages, apply/revert and recovery.
  - [ ] Verify and retain evidence: Known device IDs, driver load, desktop output, fallback after unsupported choice and rollback verified on named devices; no generic GPU support claim.

- [ ] **GAME-02 — Vulkan qualification** · **P1**
  - Baseline: Not fully qualified. Dependencies / coordination: GAME-01, QA-06.
  - [ ] Implement: Validate userspace/kernel driver compatibility and selected Vulkan workload on supported virtual or physical GPU profiles.
  - [ ] Verify and retain evidence: Enumerate device and execute known render fixture; record driver/ICD, output, failure and performance; test unsupported GPU graceful fallback.

- [ ] **GAME-03 — Steam integration** · **P2**
  - Baseline: Proposed. Dependencies / coordination: APP-02, GAME-02.
  - [ ] Implement: Offer optional Steam setup with user account and agreed distribution source; review 32-bit libraries and storage impact.
  - [ ] Verify and retain evidence: User-approved install/launch/uninstall on supported profiles; no bundled credentials or unsupported game promises.

- [ ] **GAME-04 — Proton integration** · **P2**
  - Baseline: Proposed. Dependencies / coordination: GAME-03, APP-04.
  - [ ] Implement: Qualify selected games through supported Proton versions and distinct prefixes; document game requirements and anti-cheat limits.
  - [ ] Verify and retain evidence: Declared test titles launch and complete benchmark/task; incompatible or unsupported anti-cheat shown honestly; no attempts to defeat game protections.

- [ ] **GAME-05 — DXVK/VKD3D** · **P2**
  - Baseline: Proposed. Dependencies / coordination: GAME-02, APP-04.
  - [ ] Implement: Assess optional Direct3D translation libraries and version policies with appropriate Vulkan support; isolate per-app configuration.
  - [ ] Verify and retain evidence: Known D3D samples render expected output, logs show selected translation path, unsupported driver fallback works.

- [ ] **GAME-06 — Gaming performance profiles** · **P2**
  - Baseline: Proposed. Dependencies / coordination: CORE-09, GAME-02, QA-06.
  - [ ] Implement: Offer reversible scheduler/power/notification presets with clear resource tradeoffs and no unsafe thermal override.
  - [ ] Verify and retain evidence: Compare matched profiles with frame-time/resource data; restore prior settings on game exit or crash; preserve thermal controls.

- [ ] **GAME-07 — Game compatibility catalogue** · **P2**
  - Baseline: Proposed. Dependencies / coordination: APP-07, GAME-04.
  - [ ] Implement: Record game version, graphics stack, Proton version, launcher, hardware and known limits; report exact tested workflow.
  - [ ] Verify and retain evidence: Versioned evidence displays correctly; unknown or anti-cheat issues distinct from supported; community reports clearly labelled.

- [ ] **GAME-08 — Controller support** · **P2**
  - Baseline: Proposed. Dependencies / coordination: CORE-04, SEC-04.
  - [ ] Implement: Qualify standard USB/Bluetooth gamepads and mapping UI with explicit device policy.
  - [ ] Verify and retain evidence: Input fixture verifies buttons/axes, hotplug/reconnect and suspend; no authorization bypass.

- [ ] **GAME-09 — Optional GPU passthrough** · **P3**
  - Baseline: Research. Dependencies / coordination: APP-08, GAME-01, CORE-02.
  - [ ] Implement: Evaluate IOMMU, dedicated GPU and reset support in isolated lab on approved hardware; do not reuse primary host GPU without defined fallback.
  - [ ] Verify and retain evidence: Hardware-specific feasibility report and safe repeat attach/detach/recovery in disposable guest; no promise for single-GPU, AMD/NVIDIA slicing or unspecified hardware.

- [ ] **GAME-10 — HDR and variable refresh rate** · **P2**
  - Baseline: Proposed. Dependencies / coordination: GAME-01, UI-09, UI-10.
  - [ ] Implement: Evaluate compositor, color management, display capabilities and supported GPU pipeline; restore safe display mode if no support.
  - [ ] Verify and retain evidence: Qualified HDR/VRR display demonstrates measured mode and correct fallback; multi-monitor and hotplug tests; no unsupported display claims.


### 5.8 Cross-device ecosystem

Start with local, authenticated, optional features. Keep mobile hardware separate from desktop qualification.

- [ ] **SYNC-01 — Zuno Connect device pairing** · **P2**
  - Baseline: Proposed. Dependencies / coordination: SEC-02, SEC-09.
  - [ ] Implement: Assess KDE Connect or standard protocols; pair via explicit mutual confirmation, authenticated device identity, revocation and local network controls.
  - [ ] Verify and retain evidence: Two test devices pair and reconnect; impersonation/wrong code denied; revoked device cannot reconnect; no cloud account required by default.

- [ ] **SYNC-02 — Local wireless file transfer** · **P2**
  - Baseline: Proposed. Dependencies / coordination: SYNC-01, SEC-02.
  - [ ] Implement: Offer user-approved send/receive, destination picker, encrypted transport, limits and integrity checks.
  - [ ] Verify and retain evidence: Matched file hashes, cancellation/resume and low-space behavior; unsolicited transfers denied; no arbitrary directory overwrite.

- [ ] **SYNC-03 — Cross-device clipboard** · **P2**
  - Baseline: Proposed. Dependencies / coordination: SYNC-01, UI-13.
  - [ ] Implement: Make clipboard sharing opt-in by device, restrict types and size, exclude secrets and lock state; provide clear stop control.
  - [ ] Verify and retain evidence: Allowed content transfers; denied and revoked peer requests fail; password fields and locked sessions not synced by default.

- [ ] **SYNC-04 — Shared notifications** · **P2**
  - Baseline: Proposed. Dependencies / coordination: SYNC-01, UI-05.
  - [ ] Implement: Bridge permitted notification categories with app identity and privacy controls; avoid exposing private messages on lock.
  - [ ] Verify and retain evidence: Explicit enable/revoke; DND, dismissal and private notification policy tested on both devices.

- [ ] **SYNC-05 — Encrypted file synchronization** · **P2**
  - Baseline: Proposed. Dependencies / coordination: SYNC-01, NATIVE-15.
  - [ ] Implement: Define local-first encrypted sync, conflict resolution, deletion recovery and optional user-selected backend; separate backup from replication.
  - [ ] Verify and retain evidence: Two devices synchronize exact bytes; offline concurrent edits yield defined conflict behavior; revocation and restore tested; no silent cloud upload.

- [ ] **SYNC-06 — Settings and app synchronization** · **P2**
  - Baseline: Proposed. Dependencies / coordination: SYNC-05, APP-01.
  - [ ] Implement: Sync only approved versioned preferences and app list; avoid credentials, unsupported packages and hardware-specific settings; prompt before applying changes.
  - [ ] Verify and retain evidence: Cross-device restore matches allowed preferences; incompatible settings skipped with reason; opt-out and data deletion validated.

- [ ] **SYNC-07 — Tablet device profile** · **P3**
  - Baseline: Planned/research. Dependencies / coordination: UI-14, UI-11, CORE-02.
  - [ ] Implement: Select one explicit tablet hardware/VM profile, adaptive UI, power, rotation, input and device-specific image; define minimum support.
  - [ ] Verify and retain evidence: Prototype demonstrates supported orientation and input; hardware boot/driver matrix and known limits published; no desktop ISO reuse claim.

- [ ] **SYNC-08 — Phone device profile** · **P3**
  - Baseline: Planned/research. Dependencies / coordination: SYNC-07, CORE-02.
  - [ ] Implement: Select supported hardware and evaluate boot chain, modem, calls, SMS, battery, camera, touch and recovery; stage with separate device image.
  - [ ] Verify and retain evidence: Foundational device-specific functionality and recovery proven before release; regulatory/operator and hardware limits documented; desktop qualification does not confer phone support.

- [ ] **SYNC-09 — Mobile desktop convergence** · **P3**
  - Baseline: Research. Dependencies / coordination: SYNC-07, SYNC-08, UI-09.
  - [ ] Implement: Evaluate external display/docking, keyboard/mouse, workspace transitions and application adaptation; keep mobile data isolated.
  - [ ] Verify and retain evidence: Supported device transitions between modes without data loss or inaccessible windows; resource/power measurements; clearly experimental.


### 5.9 Installation, testing and release infrastructure

Make testing repeatable and accessible without weakening the current managed, offline VM-only policy.

- [ ] **QA-01 — Standalone ZunoOS Tester** · **P1**
  - Baseline: Proposed. Dependencies / coordination: CORE-06, QA-02, QA-03.
  - [ ] Implement: Create a small launcher for macOS, Windows and Linux selecting correct QEMU guest, verifying signed index/assets and using disposable virtual disk; show architecture, acceleration and version. Network disabled by default for Managed Alpha.
  - [ ] Verify and retain evidence: Tester-specific builds verified on declared host profiles; start/pause/shutdown/log collection; no host disk change, no unexpected network, no unsafe pass-through; instructions match official release.

- [ ] **QA-02 — Verified Alpha/Beta downloads** · **P1**
  - Baseline: Partial released assets. Dependencies / coordination: CORE-06, QA-09.
  - [ ] Implement: Resolve release index and architecture-specific installer/update pair, verify signature and hashes before launch, support cached/offline imports and safe cancellation.
  - [ ] Verify and retain evidence: Wrong version/arch, partial download and altered index or asset refused; offline use works after verified import; no implicit upgrade.

- [ ] **QA-03 — VM snapshot and reset management** · **P1**
  - Baseline: Partial disposable overlays. Dependencies / coordination: CORE-06, NATIVE-15.
  - [ ] Implement: Create independent overlays, snapshot metadata, safe reset/export and cleanup, never alter golden image or unrelated files; include data-retention warning.
  - [ ] Verify and retain evidence: After reset golden image digest unchanged; selected snapshot restores expected bytes; cancel and insufficient space handled; no physical disk actions.

- [ ] **QA-04 — Automated regression and release gates** · **P0**
  - Baseline: Partial extensive tests. Dependencies / coordination: CORE-01, CORE-06.
  - [ ] Implement: Bind existing assertions and live workflows to exact candidate digests, test architecture, profile and build inputs; add independent negative controls, cold boots, interruption and data readback.
  - [ ] Verify and retain evidence: Machine-readable per-test results link raw logs/scanout/manifest; rejected pilots retained but excluded; release checker and independent reviewer agree on unmet gates; tests never exercised on user storage.

- [ ] **QA-05 — Hardware compatibility database** · **P1**
  - Baseline: Partial hardware history. Dependencies / coordination: CORE-02, CORE-04.
  - [ ] Implement: Record model IDs, firmware, driver versions, exact image/version, tested feature, result/date, issue and evidence for actual hardware.
  - [ ] Verify and retain evidence: ThinkPad, user desktop candidate and physical ARM64 status accurately distinguished; no invented supported devices or Ethernet claim; review updates against exact builds.

- [ ] **QA-06 — Standard performance benchmarks** · **P1**
  - Baseline: Partial historical measurements. Dependencies / coordination: QA-04, CORE-08.
  - [ ] Implement: Define comparable profiles: boot-to-usable, idle RAM/CPU, input latency, app cold launch, storage, graphics, runtime memory/footprint; disclose host, acceleration and load, repeat identical runs.
  - [ ] Verify and retain evidence: Median/spread and raw logs retained; same architecture/profile comparisons only; separate assigned vs used RAM and old M10 measurements; no marketing superiority claim without equivalent tests.

- [ ] **QA-07 — Tester feedback and private bug reporting** · **P1**
  - Baseline: Partial GitHub issue path. Dependencies / coordination: SEC-12, QA-01.
  - [ ] Implement: Provide structured tester reports (build, arch, QEMU, acceleration, RAM/CPU, expected/actual), severity, reproduction, known issues and private route for confidential traces.
  - [ ] Verify and retain evidence: Sample redacted reports triaged with severity and regression links; representative tester evidence separate from absence of public issues; credentials/disk images not requested.

- [ ] **QA-08 — Automated development builds** · **P1**
  - Baseline: Partial build scripts. Dependencies / coordination: CORE-11, QA-04.
  - [ ] Implement: Run pinned build/test pipeline on isolated builders; architecture-specific artifacts, manifests, SBOM, resource budget and failures; never sign or publish automatically without authorization.
  - [ ] Verify and retain evidence: Repeat clean build outputs and verify manifests; failed build blocks promotion; secrets not committed; retained previous release unaffected.

- [ ] **QA-09 — Release channels** · **P1**
  - Baseline: Partial managed Alpha. Dependencies / coordination: CORE-06, QA-04.
  - [ ] Implement: Separate nightly/engineering preview, signed Managed Alpha, closed Beta and stable channels; define per-channel support, signing, staged promotion and rollback.
  - [ ] Verify and retain evidence: Channel labels and asset scope accurate; unsigned previews cannot masquerade as signed release; channel change explicit, signed index verified and rollback supported.


## 6. Prioritized execution queue

The backlog contains **110 feature/work items**, not 110 independent release blockers. The counts reflect approved roadmap priorities, not progress.

| Priority | Items | Scheduling intent |
|---|---:|---|
| P0 | 9 | Core trust / installation / reliability / security closure |
| P1 | 58 | Desktop productization and Beta-supported scope |
| P2 | 38 | Platform and application expansion |
| P3 | 5 | Research or device-specific feasibility |
| **Total** | **110** | Track completion with evidence, not checkmarks alone |

### First engineering batch (start here)

| Order | Work package | IDs / related gates | Concrete deliverable |
|---:|---|---|---|
| 1 | Establish candidate inventory and signed release index | CORE-06, CORE-11, SEC-13, QA-04 / G0 | Frozen signed-index verification and refusal bundle, per architecture |
| 2 | Repeat full fresh install and recovery rehearsal | CORE-06, SEC-01, CORE-05 / G1 | New disposable VM records for blank install, first update, fallback, retry, rescue/restore |
| 3 | Kernel defect investigation | CORE-01, QA-04, QA-06 / G2 | Reproduction/diagnostic record, reviewed mitigation or fix, repeat stress/raw traces |
| 4 | Compatibility and sandbox closure | APP-01, APP-03, APP-04, APP-05, APP-10, APP-11, APP-14, SEC-02, SEC-09, SEC-10 / G2 | Candidate-bound lifecycle matrix incl. Android issue and signed ARM64 Windows scope |
| 5 | Native desktop/security regression | UI-01, UI-05, UI-10, UI-12, NATIVE-01, NATIVE-02, SEC-11 / G2 | Desktop and authorization matrix, measured resources, dependency review |
| 6 | Tester UX and reporting (bounded MVP) | QA-01, QA-02, QA-03, QA-07 | Verified VM launcher and private redacted feedback workflow; remain VM-only |
| 7 | x86-64 hardware and admission | CORE-02, CORE-04, CORE-09, QA-05, CORE-12 / G3-x86 | Dedicated hardware candidate, exact hardware tests, independent Beta decision |
| 8 | ARM64 physical and app integration | CORE-02, APP-05, APP-10 / G3-arm | Separate ARM64 hardware admission and signed lifecycle evidence |

Work packages 1–5 can run in coordinated parallel on isolated test storage after candidate identities and test contracts are fixed; do not allow changing the signed payload without creating a new candidate or re-evaluating affected evidence. P1 feature work is not permission to promote a release while a P0 gate remains open.

### Proposed later milestones (no calendar commitments)

- **Desktop MVP:** UI-01–07, NATIVE-01–10, essential accessibility and recovery; prioritize verified existing implementations over duplicate UI.
- **Compatibility MVP:** APP-01–05, APP-07, APP-10–11, APP-14; curate app catalogue and optional runtimes with explicit evidence.
- **Distribution MVP:** STORE-01, STORE-03, STORE-05–06, SEC-10; standard package trust and permissions.
- **Developer preview:** DEV-01–05; freeze a small public API only after internal contract and security review.
- **Graphics expansion:** GAME-01–08 plus declared hardware profiles; compare equivalent workload evidence only.
- **Cross-device/mobile research:** SYNC-01–09 in sequence (local pairing first, actual devices later).
- **Optional Windows VM and macOS R&D:** APP-08–09, APP-13 and GAME-09 remain non-blocking and isolated, not alternatives to current release work.

## 7. Common verification matrix

| Test profile | Required setup | Required evidence | Release boundary |
|---|---|---|---|
| x86-64 VM | QEMU q35, BIOS; disposable disk; declared CPU/RAM/acceleration; networking off for Managed Alpha | Signed assets/slot digests, ordinary login/boot, update/fallback/retry, file/app persistence, refusal cases | Current tester profile |
| ARM64 VM | QEMU virt, UEFI; disposable disk; declared CPU/RAM/acceleration/page size; networking off | Same matrix with native ARM guest, optional FEX and Android results where offered | VM-only until separate hardware approval |
| Low-memory | Identical guest/profile across baseline and candidate; declared ZRAM/limits; multiple repeat trials | Idle usage (not assigned RAM), peak memory/swap, time to usable UI, cold launch, I/O pressure and recovery | No unsupported minimum-system-requirements claim |
| Networked app/driver lab | Explicitly approved isolated network; test accounts and disposable VM | Positive/negative traffic, file/device permissions, security review, clean shutdown | Separate development profile, not current public Alpha |
| ThinkPad physical | Dedicated hardware image, approved test disk, exact model/firmware/drivers | Install, boot, update/rollback, rescue, display, input, audio, Wi-Fi, USB, suspend, persisted data | Future independent x86 admission |
| Desktop candidate | i5-9600K, 16 GB DDR4, RX 590/UHD 630; only after hardware safety and separate image approval | Exact hardware inventory, GPU selection, storage and recovery paths; protect existing system and data | Future; no current physical authorization |
| Physical ARM64 | Explicit board/device, firmware and image; qualified safe storage | Drivers, boot trust, native/runtime workflows, updates and recovery | Future independent ARM admission |

Capture all tests against exact candidate, architecture, build, host, acceleration, guest RAM and storage. Where applicable verify payload and data readback independently; record actual UI/pixels rather than status text alone. Keep raw negative and failed pilots; never silently replace them with successful retries. Use synthetic test data, no private credentials, no disk images or private keys in public reports. Establish performance gates before accepting results. Historical M10/F12 values are reference points, not a fixed target for a larger future product.

## 8. Definition of done (every work item)

- [ ] Scope and supported configurations agreed; owner and reviewer assigned.
- [ ] Dependencies/interface contracts reviewed; upstream license and provenance checked.
- [ ] Implementation integrated without breaking minimum baseline or requiring optional runtimes by default.
- [ ] Unit/component tests, real end-to-end workflow and negative/refusal tests pass for declared profile.
- [ ] Data retention, rollback, interrupted/low-space operation and permissions tested where relevant.
- [ ] Resource and performance observations recorded against a predeclared budget; limitations not hidden.
- [ ] Exact source revision, build/manifest digests, test data, logs and screenshots/readback stored in approved evidence location.
- [ ] Independent review complete; failure modes, unsupported cases and release notes documented.
- [ ] Feature accepted only in approved channel; historical or unsigned proof stays labelled as such.

### Work-item tracking record (copy for each ID)

```text
ID:
Title:
Owner:
Reviewer:
Priority / phase:
Status:
Candidate tag/build:
Source revision:
Architecture and test profile:
Dependencies or coordinated contracts:
Implementation notes:
Acceptance checks / test IDs:
Evidence paths or artifacts:
Measured resources:
Known limitations / blockers:
Security and license review:
Result / independent review date:
Release/channel decision:
```

### Change control

Record proposed reprioritization, scope impact, affected signed artifacts, required evidence reruns and owner approval. Do not weaken a required gate to meet a date. Version this roadmap under the engineering repository when an approved scope changes. Keep a separate release readiness checklist as the authoritative admission mechanism; this document neither replaces it nor independently admits a release.

## 9. Source and reference register

Internal ZunoOS source (local engineering tree; references are paths inside that project):
- `README.md` — native architecture, pinned build, project boundaries; historical checkpoint details.
- `docs/Beta-Readiness-1.3.16.md` — 13 December 2026 review, hold decision, exact current evidence/limits.
- `docs/ZunoOS-1.3.16-QEMU-Prerelease.md`, `docs/ZunoOS-1.3.16-QEMU-Test-Guide.md` — current managed tester instructions.
- `docs/Release-Readiness-Checklist.txt`, `scripts/release_readiness.py`, `scripts/review-beta-1316.py` — existing gate and audit tooling.
- `docs/milestones.md`, `docs/M7-report.md`, `docs/M10-report.md` and retained M10 complete verified results — historical native and Windows proof/measurement scope.
- `docs/F6-ARM64-Optional-Runtime.md`, `docs/F12-ARM64-Fresh-Windows-Install.md`, `docs/F14-ARM64-Notepad-Plus-Plus.md`, `docs/F15-ARM64-Notepad-Uninstall.md` — optional runtime and scoped lab/development results (15–16 December).
- [Public Managed Alpha release](https://github.com/appajid/ZunoOS/releases/tag/v1.3.16-managed-alpha.1) — documentation and release assets, not complete source.

External reference projects reviewed on 18 December 2026 (for architecture, concepts and later code review):
- [SimplyLuma source](https://github.com/SimplyLuma/luma) and [Luma developer platform](https://hub.simplyluma.com/developer/docs/introduction), [Try Luma](https://simplyluma.com/try). Original Luma code declared Apache-2.0; third-party code/media/documentation may differ. Review actual files.
- [Wild OS source](https://github.com/wildorigins/wildos), [project documentation](https://help.wildos.io/getting-started/what-is-wild-os/), [Windows mode](https://help.wildos.io/windows-mode/what-is-windows-mode/). Repository declared GPL-3.0; Windows mode requires legitimate Windows licensing, with delivery separate from the open-source base.
- [PureDarwin source](https://github.com/PureDarwin/PureDarwin), [handbook](https://puredarwin.org/handbook/_Handbook.html), [release](https://puredarwin.org/). Mixed upstream components and Apple/PureDarwin licenses; review file-specific restrictions and attribution. XNU or macOS compatibility must not be assumed portable to Linux.
- Other upstream candidates to evaluate, not approved dependencies: Flatpak/Flathub, Wine, FEX, Waydroid, QEMU/KVM/libvirt, Proton, DXVK/VKD3D, KDE Connect, Mesa. Review technical fit, licensing and footprint before importing.

## 10. Owner decisions pending

- [x] Approve this proposed backlog and priority definitions. Owner approval recorded 18 December 2026.
- [ ] Confirm exact signed candidate and which P1 functions are essential for closed Beta (do not expand before Alpha blockers close).
- [ ] Approve first-party licensing decision and third-party integration policy.
- [ ] Confirm hardware profiles, safe physical-test storage and admission review authority.
- [ ] Choose packaging/SDK/API strategy and optional-runtime support policy.
- [ ] Agree measured performance budgets and tester privacy/consent approach.
- [ ] Approve separate R&D plans for full Windows VM, mobile and macOS compatibility, or defer them.

**Conclusion:** prioritize acceptance of the current Alpha engineering work before broadening feature scope. Reuse existing tested implementation rather than starting over. The long-term differentiator remains a lightweight native ZunoOS desktop with optional application runtimes for multiple ecosystems and separately proven hardware support.

*Roadmap approved by the project owner on 18 December 2026. No individual task or release gate is marked complete by that approval. Prepared as a planning and implementation checklist. No build, live test, code import, signing-key action, repository edit, physical disk modification or release promotion was performed to create this document.*
