from pathlib import Path
import json
E=Path('evidence/a3.1-r1');v=json.loads((E/'artifact-verification.json').read_text());assert v['result'].startswith('verified')
env=json.loads((E/'recovery-tool-environment.json').read_text())
text='''ZunoOS A3.1 — verified bounded encrypted-image recovery qualification
20 November 2026

Outcome
Eight accepted QEMU workflows passed across x86-64 and ARM64: three-wrong-key
refusal, complete header/keyslot-loss refusal, matching-backup recovery boot and
separate disk-key cold boot for each target. Four independent read-only decrypted
state audits and two headerless-state/boot-filesystem checks passed. Six final
Root A payload readbacks and GPT primary/backup checks passed. This completes
bounded image recovery qualification, not production/hardware recovery readiness.

Scope and inputs
Accepted inputs remain A2.4 R3 immutable ordinary/cold normal.img profiles, with
the saved 16-byte note and native app counter 5, and their private header backups.
No new credentials, source OS binaries, packages, services or idle timers were
introduced. Existing C++/Rust desktop/PAM/provisioning code and compressed Root A
payloads are unchanged. Engineering Python/shell helpers run outside the normal
OS in the retained Linux compiler/recovery environment, not as new OS services.
Added normal desktop root bytes: ZERO. No new RAM/boot/install-speed measurement
or architecture performance comparison is claimed.

Failure tests
Each wrong-key copy received three invalid credentials. It powered off with
M12_UNLOCK_FAILED_NO_DESKTOP, no greeter/desktop/PAM session, and no try=1. Each
header-loss copy had the entire original header/keyslot prefix deliberately
zeroed. The prefix size was validated against original LUKS segment offset and
private backup size BEFORE damage; it did not include encrypted file data.
The damaged volume failed isLuks and boot refused it before showing a desktop.
The final independent check also confirms both otherwise-valid intended keys
cannot open that headerless volume. Boot state remains A_OK=1, A_TRY=0: failed
human unlock/header recognition did not consume a health trial. These are
controlled faults on separate copies, not edits to an accepted source/back-up.

Restoration and refusal
Only a NEW recovery copy receives header restoration. The locally trusted
per-install binding records exact backup SHA256/size/LUKS UUID, disk GUID, source
and state/data geometry. The helper checks backup binding before any writable
image open, then verifies held regular-file identity, distinct source/profile,
GUID, GPT checksums and encrypted-state geometry. Supplying the other install's
backup is refused; before/after target header hashes agree. Existing cryptsetup
luksHeaderRestore then restores the correct backup. UUID is checked again and
the loop detached. This is an engineering guard, not new cryptsetup behavior or
a production signature; operator custody/trust in the manifest still matters.

Before first recovery boot, the encrypted DATA region of each accepted case was
compared with the pinned original source SHA. Wrong-key and header-loss tests
left that region unchanged; matching header restoration also left it unchanged.
The independent x86 R2 candidate repeated this proof from a fresh damaged copy.
Normal later boot/journal activity can change ciphertext; equality after boot
is not claimed. Damaged prefixes remain zero and negative cases are frozen.

Positive target workflows
Restored images unlock using the intended recovery key, confirm healthy slot A
and a protected sign-in view, refuse the old shared desktop password, and accept
the new password. Native Files reopens exactly A22 saved safely from the existing
note. Lock/wrong unlock/correct unlock, sign-out, fresh sign-in and clean poweroff
pass. A separate cold boot uses the disk key and repeats data/session checks.
The Settings/app picker is not used, so the application open counter stays 5.
No QA observer/share or target network is injected. QEMU uses 1GiB/2vCPU, virtio
graphics, HD2 raw image storage; ARM HVF/host and x86 TCG/max. Some independent
runs overlap; elapsed time is not a performance benchmark.

Initial x86 pointer observation and exact accepted cases
R1 x86 restoration/data-prefix proofs passed and its first positive boot reached
healthy authenticated Home, but the first Files dock click lacked an acknowledgement.
The run was interrupted. ACPI cleanup did not stop it within the controller's
cleanup bound and QEMU SIGTERM was used. Preserve that unclean/incomplete pilot;
it is NOT a runtime pass or a clean-shutdown claim. The OS/pointer root cause is
unproven and remains related to the existing cold-input reliability observation.

A fresh x86 R2 image was restored again from the pristine header-loss evidence,
not copied from the unclean GUI pilot. Its controller retains baseline Home
skin-publish/fade readiness and uses existing keyboard navigation (Ctrl+1 Files,
search, File menu/Power) without a silent pointer retry. Recovery and cold target
workflows pass. Keyboard success is NOT an OS pointer fix or a pointer-reliability
qualification. That release gate remains open. ARM positive R1 workflows use
pointer/keyboard normally and pass. No root/runtime patch was required here.

Accepted negative cases, both ABIs: build/a31-r1-ARCH/wrong-keys.img and damaged.img.
Accepted positive recovery/cold cases: build/a31-r1-arm64/recovered.img and
build/a31-r2-amd64/recovered.img. All accepted cases frozen 0444 after testing.
R1 x86 recovered.img is retained separately as an unaccepted pilot, never a
substitute for the final R2 case. Preserve all inputs, backups, logs and paths.

Independent stopped-state evidence
Four read-only encrypted-state audits (wrong-key and recovered, both ABIs) use
recovery-key opening, ro,noload mounts and e2fsck -fn exit 0. Intended disk and
recovery keys still work, old shared keys refuse and exactly two keyslots remain.
Account/shadow hash, machine/LUKS identity, exact user/app file bytes and private
ownership/modes match A2.4, including app counter 5. No note is manufactured by
the recovery helpers. Two headerless checks verify refusal and clean boot
filesystems separately. Boot state remains ORDER=A B, A_OK=1, A_TRY=0.
Six complete Root A SHA ranges match accepted source bytes. All primary/backup
GPT header and entry-table CRCs, GUIDs and geometry match the installation. IDs
are intentionally preserved across recovery clones, not regenerated.

Case identity is payload SHA plus data/key/GPT audits and frozen file identity,
not a claimed full raw-case checksum. Frozen negative ciphertext hashes are
reused only after matching inode/size/mtime/mode; recovered post-boot Root A is
actually read back. The compiler detaches loops, has no SDK mounts, remounts root
read-only and powers off. Its stopped QCOW check reports no errors. All accepted
runtime cases and final compiler shutdown cleanly; the excluded R1 x86 pilot did not.

Recovery environment actually used
'''
for k,value in env.items():text+=k+': '+value+'\n'
text+='''Offline header restoration used the retained ARM64 Linux compiler environment
for both regular-image formats. Actual x86-64/ARM64 target kernels and desktop
workflows ran separately in QEMU. A standalone native x86 recovery environment,
physical drives and reference-device firmware recovery are not qualified.

Artifacts, guide and remaining gates
Canonical acceptance is evidence/a3.1-r1/verified-results.json, referring to R1
and R2 runtime records with their actual controller hashes. Source/evidence/report
publication is HD2/releases/A3.1 with an independent archive/member readback
receipt. Private QA credentials, encryption-header backups and signing keys are
excluded. Raw images remain in their original HD2 profiles; no physical USB was
written. Read A3.1-operator-guide.txt and A3.1-reproduction.txt for exact scope.

Recovery requires the exact compatible backup and a valid credential. It does
not reconstruct corrupted encrypted file data, qualify stale-backup/key-rotation
revocation or turn a local manifest into production signing/verified boot.
A2 sleep/authorization and input reliability remain open; A3.2 ordinary-installer
packaging/interruption and wider recovery/update qualification, A3.3 trust/custody,
hardware and other Alpha/Beta gates still follow. Physical ARM64/current-build
ThinkPad pending. No Alpha/Beta admission or broad hardware-support claim follows.
'''
Path('docs/A3.1-results.txt').write_text(text)
