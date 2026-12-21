from pathlib import Path
import json
E=Path('evidence/a2.4-r3');v=json.loads((E/'artifact-verification.json').read_text());assert v['result'].startswith('verified')
text='''ZunoOS A2.4 — verified bounded single-account console provisioning
20 November 2026

Outcome
Two complete fresh encrypted installations and four ordinary/cold desktop QEMU
workflows passed across x86-64 and ARM64. Native validation, actual terminal
refusal/cancellation, new disk/recovery/PAM credentials, repeated desktop sessions
and independent stopped-state/payload/identity checks passed. The bounded A2.4
console provisioning scope is complete. This is an engineering checkpoint, not
Alpha/Beta admission or a general graphical/hardware installer release.

What changed
A small C++ zuno-provision console tool hides and confirms three independent
operator-chosen credentials, then hands sealed anonymous descriptors to the Rust
installer. No credential is passed through argv/environment or an ordinary
frontend scratch file. Both credential-owning processes disable core dumps and
mark themselves nondumpable; buffers are wiped on normal/handled frontend exits.
Terminal settings are restored on rejection, EOF and tested handled interruption.

The existing Rust installer now independently refuses desktop passwords outside
16..128 printable English keyboard bytes, matching actual desktop password input.
Previously it accepted up to 4096 bytes, allowing an untypeable desktop credential.
It also independently refuses reuse among disk/recovery/desktop credentials.
Existing exclusive regular-file target, trusted pin/digest, architecture/geometry,
copy readback, new identity, encryption and private header-backup behavior remain.
The internal desktop account/UID stays fixed. The operator chooses credentials;
this does not claim arbitrary usernames, multiuser isolation or password rotation.

Verified tests
Six Rust unit tests per native ABI passed, including 16/128-byte boundaries,
15/129/4096-byte refusal and nonprintable/NUL/newline refusal. Four actual PTY
scenarios per ABI cover short, overlong, unsupported and signalled input, with
no destination, no input echo and restored terminal flags. Strengthened PTY
checks confirm zero core size while waiting for input. Native ELF/source/binary
checks verify PIE, immediate RELRO, non-executable stack and exact SDK identity.

Each final QEMU installer exercised mismatch, short, reused, EOF, nonterminal
and existing-target refusal, then actual hidden confirmed entry for a complete
fresh install. Each positive install verified source and copy hashes, initialized
new GPT/EFI/filesystem/machine identities, two independent LUKS key slots, a new
PAM credential, locked root, removed account seed/scratch files and a private
header backup. The serial logs contain none of the entered QA credentials.

On each new ordinary desktop copy, both previous shared disk keys were rejected
before the new disk key unlocked encrypted state. The old shared desktop password
was rejected; the new one started the PAM session. Healthy slot A, note creation,
Settings maximize/restore, read-only picker grants and descriptor closure,
lock/wrong unlock/correct unlock and three extra full sign-in/app/lock/unlock/
sign-out cycles passed. Each ordinary run records five session admissions, four
sign-outs and four app reads, then a fresh login and clean poweroff. A separate
cold boot unlocked with the new recovery key, reopened the exact 16-byte note,
repeated native app/lock/logout/new-login checks and powered off cleanly. Total
persisted app-open counter is 5. These ordinary boots inject no QA observer/share.

Independent stopped-state checks
Factory installed and final ordinary/cold disks were each opened read-only using
the new recovery key: four audits total. Both new keys were independently tested;
both old shared keys refused; exactly two LUKS slots were present. e2fsck -fn
returned 0; data mounted ro,noload. Factory zuno-user/zuno-app storage is empty;
final user storage contains exactly the saved 16-byte note and its recent-file
record, with correct ownership/private modes. English keyboard defaults remain
in memory until explicitly selected, so no preference file is invented by tests.
Application state contains exactly the expected counter. No initial account
seeds or temporary etc remain. Root is locked; new machine IDs/LUKS UUIDs/shadow
hashes differ across the two installations, and cold boots preserve identity.

Four complete Root A payload range SHA readbacks match accepted A2.2/A2.3 bytes.
Primary and backup GPT CRCs pass; fresh disk/partition IDs differ from source,
geometry matches, and identity remains stable across the ordinary clone. Boot
state is ORDER=A B, A_OK=1, A_TRY=0. Case identity is scoped to payload hashes plus
state/GPT/key audits, not a newly claimed full raw-case checksum. Root B/update
rollback was not re-exercised. The compiler detached maps/loops, removed SDK
mounts, remounted root read-only and powered off; its stopped QCOW check passed.

Footprint
The normal desktop root is byte-identical to the accepted A2.3 payload: ARM64
410,488,832 compressed bytes; x86-64 421,941,248. Added desktop root bytes: ZERO.
No normal desktop package, background service, framework or timer was added.
The provisioning tools run only in the offline installer environment.
'''
for a in ['arm64','amd64']:
 r=v['architectures'][a]['tools_bytes'];text+=f"{a}: C++ setup {r['zuno-provision']:,} bytes; Rust installer {r['zuno-install']:,} bytes.\n"
text+='''This milestone does not claim new minimum-RAM, desktop-memory, idle-CPU or boot
speed measurements. It preserves unchanged qualified desktop code and avoids
resident setup overhead. QEMU uses 1GiB/2vCPU, no NIC, HD2 storage; ARM uses HVF,
x86 uses TCG. Some development preparation/install work overlapped; no install
or architecture performance comparison is inferred from elapsed times.

Bugs and failed pilots retained
R1 frontend cancellation failed: signal() restarted the blocked input read.
R2 uses sigaction without restart; cancellation/echo checks pass on both ABIs.
R2 disk preparation incorrectly removed the nonsecret internal boot-health token
while clearing old test-user data. ARM installation passed, but boot health
correctly rejected that state and recovery refused a nonexistent healthy slot.
R2 x86 installation was stopped as obsolete, retaining its partial disk/log; it
is NOT a pass. R3 restores only required internal marker/schema metadata while
keeping user/app data empty; both installs and all ordinary/cold boots were run
fresh. No health check was disabled or weakened. The missing host readelf audit
was separately corrected to execute the existing SDK tool, without binary changes.
Keep all R1/R2 paths and failure evidence; never substitute them for R3.

Artifact identities and publication
Final profiles are HD2 build/a24-r3-{arm64,amd64}; installed.img is the never-
booted factory master; normal.img holds accepted ordinary plus cold state. Both
are frozen 0444 after successful audits. Templates have full SHA pins and are
credential-free/locked scaffolding, with required nonsecret health metadata.
Native binaries are the qualified R2 builds, copied byte-identically into R3;
R2 disk profiles remain rejected. Unchanged product roots were independently
extracted: 14,287 ARM and 15,012 x86 regular files contain none of the previous
three shared fixture-password strings; immutable seed accounts have no unlocked
password hash. This is a regular-file byte scan, not a recursive decoder for
all embedded compressed formats. The retained interactive initrd has no built-in
unlock password; new encrypted-state keys are created by the installer.

Canonical acceptance: evidence/a2.4-r3/verified-results.json. Native source,
terminal and root audits are in evidence/a2.4-r2; final installer/desktop/state/
identity records are in evidence/a2.4-r3. Local publication is HD2/releases/A2.4
with an independent archive/member readback receipt. Private generated QA
credentials and installed.luks-header files are omitted from source/evidence
archives. They remain private local test inputs/backups; never publish them.
Historical shared-fixture images remain preserved for reproduction and are not
new deployable candidates. No physical USB or personal drive was written.

Limits and next gates
This is single-account console setup, not a graphical first-boot wizard, a
multiuser manager, live password-change flow or general physical installer.
Generation/session boundaries retain the A2.2/A2.3 fixed-account limits. SIGKILL,
privileged kernel/debugger access and unmanaged copies cannot be treated as
normal cleanup or universal secret revocation. Development trust remains; new
credentials do not establish production signing, verified boot or distribution
supply-chain readiness. Read A2.4-provisioning-contract.txt and reproduction.

Physical ARM64/current-build ThinkPad testing remain pending. Sleep/authorization
and candidate-wide admission must be reconciled against the release-readiness
checklist before closing the full accounts/session release gate. Production
trust/update work, broader install/recovery, accessibility/daily-app scope and
Alpha feedback gates remain. No Alpha/Beta admission is promoted by A2.4.
'''
Path('docs/A2.4-results.txt').write_text(text)
