from pathlib import Path
import json
E=Path('evidence/m14.9-r1');r=json.loads((E/'verified-results.json').read_text());assert r['status']=='M14.9 observer-free candidate boot and persistence verified'
s='''ZunoOS M14.9 — observer-free candidate boot, fallback and persistence

Verified bounded development qualification on x86-64 and ARM64 in QEMU.
Bulk artifacts: Macintosh HD2 build/m149-r1-{arm64,amd64}. Physical ARM64 and
current ThinkPad M14 testing pending. USB unchanged; production release open.

Ten workflows use the unchanged normal initrd, no host file/bundle/tool share,
no test observer and no observer protocol. Per architecture, one healthy-B disk
is booted three times: first boot creates and reopens custom text, cold boot
reopens it, and recovery-key boot reopens it again. Another disk intentionally
boots unhealthy B, automatically falls back to healthy A, saves/reopens text,
and cold-boots A to reopen that text. These are explicit persistence chains,
not independent fresh disks presented as a reboot test. Each QEMU process starts
firmware afresh; virtual cold boot does not establish physical power-cycle or
unexpected-power-loss durability.

System details shows actual architecture/kernel/version/slot/request state in
every flow, refreshes on request and does not poll during the observed idle
window. First healthy and recovered boots also exercise native Settings
maximize/restore, read-only document grant, wrong-password refusal and correct
PAM unlock. Every flow uses native GUI shutdown. The unhealthy B must emit a
health failure, then boot and confirm A; it must never confirm B healthy.
Screenshots verify the reopened text rather than only a success message.

Candidate disks were already staged by the real signed updater in accepted
M14.8 diagnostic workflows. Their initial full-image hashes are checked before
any edit. M14.9 changes only boot configuration/trial counters on fresh writable
copies, removes the copied diagnostic initrd and empty diagnostic mountpoint,
and then runs ordinary boots. It qualifies observer-free B boot/recovery and
fallback, not a fully uninstrumented A-side installation or complete migration.
The before/after fixture preparation is recorded explicitly. Existing receipt,
identity, credentials and complete inherited user tree are preserved.

No product C++/Rust source, root payload, native executable, dependency, kernel,
driver, initrd or security policy changes. Root/native footprint growth: zero.
No new resident service. All 105 relevant product/configuration source files
match the accepted M14.8 publication. Actual final A/B payload hashes match the
accepted M14.8 v1/v2/badboot payloads; normal-initrd/native protections and
QA-removal proofs are inherited through that whole-payload identity.
No recompilation is claimed or needed for unchanged binaries. System retains
its M14.8 development label because the tested product payload is unchanged.

Independent stopped-disk read-only audits check encrypted state, credentials,
identity, every inherited native user file and the new custom-text file plus exact native recent-file metadata,
contents/ownership/mode, unchanged update receipt, absence of persistent tools
and inbox content, primary/backup GPT CRCs, exact slot contents, final boot
eligibility and normal-initrd configuration. No diagnostic initrd remains on
these copies. Original screenshot review, two complete reads/freeze of all
four final images, clean compiler shutdown and no-error compiler-container check
precede acceptance. Local source/evidence publication is separately read back.

Target profile: 2CPU/1GiB/noNIC/1024x768/rawHD2; ARM virt EFI/HVF/4KiB, x86 Q35
BIOS/TCG. No preparation/audit/bulk hashing during target runtime. No increased
resource budget or cache dropping. System memory is a request-time snapshot;
this milestone does not provide a controlled idle-RAM/CPU or boot-speed benchmark.
M14.8 measured diagnostic resource results remain the inherited reference only.

Limits: production credentials/key custody/verified boot, fully ordinary A-side
installation, complete login-manager lifecycle, general same-UID isolation and
traffic confidentiality remain open. Physical ARM64/current ThinkPad/driver/
suspend, new Windows/macOS/mobile and hardware performance are not qualified.

Retained audit correction: the initial tree expectation omitted the native
.recent-files record created by opening the note. Read-only review identified
exactly the note and this expected metadata. R2 validates its exact encoding,
content hash, mode and ownership and reruns all four audits. Product/runtime
bytes stay unchanged; the failed audit recipe/log/exit remain preserved.
See docs/M14.9-audit-correction.txt. No validation budget was raised.

Evidence: evidence/m14.9-r1/verified-results.json. Reproduction:
docs/M14.9-reproduction.txt. Exact raw images remain on Macintosh HD2; private
signing keys are never included in source/evidence publication.
'''
Path('docs/M14.9-results.txt').write_text(s)
