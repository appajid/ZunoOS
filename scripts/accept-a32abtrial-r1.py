from pathlib import Path
import json,hashlib,subprocess
E=Path('evidence/a3.2-abtrial-r1')
def read(n):return json.loads((E/n).read_text())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
rows={}
for a in ['arm64','amd64']:
 r=read(a+'-runtime-verification.json');assert r['result']=='verified' and r['healthy_starts']==6
 cut=read(a+'-cut-state.json');assert cut['unconfirmed_B_trial_consumed'] and cut['original_never_repaired_or_booted']
 state=read(a+'-resume-state.json');assert state['filesystem_clean_after_recovery'] and state['source_shadow_hash_unchanged'] and state['source_machine_id_unchanged']
 transition=read(a+'-receipt-transition.json');assert transition['fresh_retry_request_id'] and transition['both_install_receipts_ready']
 artifact=read(a+'-artifact-verification.json');assert artifact['original_cut_unchanged'] and len(artifact['images'])==2
 payload=read(a+'-payloads.json');assert payload['reused_without_modification'] and payload['additional_growth_bytes']==0 and payload['native_tests_inherited_not_rerun']
 inp=read(a+'-input-identity.json');assert inp['result']=='verified exact accepted input copy' and inp['source_accepted_sha256']==inp['clone_preboot_sha256']
 env=dict(l.split('=',1) for l in (E/(a+'-resume-grubenv.txt')).read_text().splitlines());assert env=={'ORDER':'A B','A_OK':'1','A_TRY':'0','B_OK':'1','B_TRY':'0'}
 rows[a]={'runtime':r,'original':cut,'final_grubenv':env,'QA_growth_bytes':payload['QA_growth_bytes']}
images=read('image-identity.json');assert images['result']=='verified' and len(images['cases'])==4 and images['complete_B_proven_at_unconfirmed_trial_stop'] and images['B_unchanged_by_boot_and_rollback']
assert all(read('compiler-final-clean.json').values())
assert 'No errors were found' in (E/'compiler-container-check.txt').read_text()
assert read('visual-inspection.json')['result']=='verified'
assert 'ABTRIAL_HOST_AUDITS_PASS' in (E/'host-audits.log').read_text()
(E/'artifact-verification.json').write_text(json.dumps({'result':'verified','architectures':{a:read(a+'-artifact-verification.json') for a in rows},'full_image_readbacks':4,'slot_GPT_checks':4},indent=2)+'\n')
(E/'footprint.json').write_text(json.dumps({'default_root_growth_bytes':0,'new_default_services':0,'native_changes_this_checkpoint':False,'previous_fixed_updater_retained':True,'additional_root_growth_bytes':0,'other_native_binaries_kernel_unchanged':True,'new_resident_services':0,'QA_roots':{a:read(a+'-payloads.json')['roots'] for a in rows},'new_performance_benchmark':False},indent=2)+'\n')
report='''ZunoOS A3.2-abtrial — VERIFIED bounded authenticated trial-boot interruption
22 November 2026

Scope: actual QMP stop/quit after B encrypted-state authentication succeeds and
initrd sync/unmount publishes M12_BOOT_TRIAL slot=B try=1, before B health/Mark.
No OS/test injection added: exact accepted corrected A3.2-abrollback-r2 A/B roots,
Rust updater, kernel and development-signed bundle reused with verified SHA pins.
Fresh input raw clones match accepted R2 recovered-image full SHA before boot.
No native recompilation or new unit-test run claimed. Prior 13 tests/ABI and
completion-race fix qualification inherited from the accepted R2 checkpoint.

Both x86-64 TCG and ARM64 HVF use 1GiB/two vCPUs/no NIC, kernel7.3.4-zuno-m12.
Four VM workflows, twelve healthy starts plus two interrupted/unconfirmed B
attempts (fourteen total OS boot selections), two actual VM stops. Original
cut.img frozen0400 after cut; no boot, repair or journal replay on originals.
Exact pre-use full-hash clones alone recover and are frozen444 after testing.

Per ABI: initial A desktop/login/lock/logout/note checks; real signed update A->B;
B unlock current recovery key; synced trial1 marker; QMP stop verifies paused,
then quit. Original B has no health/confirmation/observer-ready receipt. Original
read-only boot-state audit requires ORDER B A, A_OK1/A_TRY0, B_OK1/B_TRY1.
Fresh recovery VM automatically skips used/unconfirmed B and boots A first,
without operator rollback or reinstall. Healthy A account/files verified before
fresh signed UPDATE. New request ID differs from original ready install request;
B health succeeds, guest reboot B succeeds, real RAUC CLI operator rollback
selects A then ordinary reboot A, followed by another guest reboot A and clean
off. All healthy starts check identity/shadow/kernel/fixed-updater hash, idle
RAUC/worker PIDs, current credential login/old login refusal, lock/wrong unlock
refusal/correct unlock, saved note and logout/cleanup. Full file-tree hashes,
modes and ownership match across slots and recovery.

Install completion and boot health are distinct: original update receipt remains
ready because installation finished. It is NOT called an interrupted pending
install. The consumed trial flag, automatic A boot before retry and lack of B
confirmation prove the boot-health interruption boundary. Human unlock prompt
is not the cut: initrd deliberately resets TRY0 before prompting, then syncs TRY1
after successful authentication. Two current keys alternate through workflows;
independent stopped audits validate both keys/old-key refusals, matching private
header metadata, unchanged accounts/shadow/user files, root locked, seed absent,
empty app tree and final clean fsck0. Original noload recovery flags/fsck recorded
below, separate from recovered-state cleanliness.

Four whole-image readbacks and four whole-slot/GPT comparisons pass. Primary and
backup GPT CRC/identity/geometry match source; A matches exact reused root and
retained source tail, complete B matches accepted signed payload. Whole A/B slots
remain unchanged across cut/recovery/retry/rollback. Final ORDER A B, bothOK1 and
TRY0. Original image hashes unchanged after all readonly inspections. No product
issue or new product fix required in this checkpoint. No growth in default or QA
roots, native binaries or resident services; no new RAM/boot-speed benchmark.
Compiler audit loops/SDK mounts removed, root readonly, clean shutdown and stopped
QCOW check pass. Screenshots manually inspected on both architectures.

Local engineering source/evidence/report publication on Macintosh HD2 is verified
with archive/member/file readbacks, excluding private QA values, LUKS headers and
signing keys. Development public certificate only; not a consumer installer or
production-trust release. Craft remained clean-room, no binary inspection/access
change; direct source/runtime audits used. Google Drive remains closed, USB
unchanged. Physical ARM64/current-build hardware remain pending. VM stop after
explicit initrd sync does not qualify physical cache loss, cuts during GRUB/env
writes or arbitrary state-schema downgrades. Full A3/Alpha/Beta remain open.

Beta path: reconcile this bounded result into a finite A3.2 closure review before
another interruption increment; identify remaining release blockers and excluded
claims. Then A3.3 trust/custody, outstanding A2 and A4 gates, A5 internal Alpha,
A6 representative use/current x86 hardware and blocker closure, B1 closed Beta.
ARM64 may remain experimental QEMU-only for x86-beta; physical ARM64 is mandatory
for dual-beta claims. See the dated Beta-readiness status for exact gate limits.
'''
for a,row in rows.items():
 q=read(a+'-payloads.json');report+=f"\n{a}: updater binary growth={q['roots']['v1']['updater_bytes_growth']} bytes; A/B compressed-root deltas={q['roots']['v1']['QA_growth_bytes']}/{q['roots']['v2']['QA_growth_bytes']} bytes.\n"
 c=row['original'];report+=f"\n{a}: original needs_recovery={c['needs_recovery']}; readonly fsck exit={c['readonly_fsck_exit']}; original GRUB={c['grubenv']}; QA root delta={row['QA_growth_bytes']} bytes relative preceding QA root.\n"
Path('docs/A3.2-abtrial-results.txt').write_text(report)
Path('docs/A3.2-abtrial-plan.txt').write_text('ZunoOS A3.2-abtrial — VERIFIED bounded checkpoint\n'+report.split('\n\n')[1]+'\nSee results and canonical evidence/a3.2-abtrial-r1/verified-results.json.\n')
Path('docs/A3.2-abtrial-operator-guide.txt').write_text('Preserve build/a32abtrial-r1-{arm64,amd64}/cut.img0400 after interruption; never boot/repair/replay originals. Only exact hashed resume copies recover. Reuse accepted corrected R2 roots/bundle unchanged, keep all prior profiles. Original ORDER B A B_TRY1 is an unconfirmed consumed attempt, not a failed install; receipt remains ready. Automatic A fallback occurs before fresh signed retry. Privileged RAUC CLI rollback, not GUI. Current physical hardware/ARM64 pending; USB unchanged. No physical/cache-loss/during-env-write guarantee or Alpha/Beta admission.\n')
Path('docs/A3.2-abtrial-reproduction.txt').write_text('Guard HD2 with storage launcher. prepare-a32abtrial-r1.py exclusively clones accepted R2 recovered raw/root/bundle inputs, verifies hashes against accepted manifests. sequence-a32abtrial-r1.py ARCH runs real A update and stops at successful B unlock/synced trial1 before Mark; freezes original, hashes exact recovery clone, verifies automatic A, fresh B retry/reboot, operator A/reboot. final-a32abtrial-audits-r1.sh audits original/final encrypted state readonly and shuts compiler cleanly. monitor-a32abtrial-host-r1.py verifies logs/full reads/slots/GPT. Inspect screenshots, check stopped compiler container, accept/publish. Never alter credentials/keys or reuse historical output names. Native tests inherited, no rerun claimed.\n')
note='''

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
'''
for n in ['AGENTS.md','README.md','docs/milestones.md','docs/Release-Readiness-Checklist.txt','docs/A3-plan.txt','docs/A3.2-remaining-matrix.txt']:
 p=Path(n)
 if not p.exists():continue
 with p.open('a') as f:f.write(note)
beta=Path('docs/Beta-Readiness-Status-2026-11-22.txt')
beta.write_text('''ZunoOS — path to closed Beta, reconciled 22 November 2026

Decision: engineering qualification; NOT admitted to Alpha or Beta.
Current bounded update checkpoint: A3.2-abtrial, verified x86-64 and ARM64 QEMU.
This closes one authenticated trial-interruption case, not the entire A3 gate.

What is already available: the native desktop/Files/editor/settings/input-library
engineering baseline, single-account encrypted setup, login/lock/logout and
bounded cleanup, encrypted recovery and many installer/update/rollback failure
checks. These have identified-image QEMU evidence; they are not blanket release
or current-device certification. The completion-race fix is retained unchanged.

Remaining acceptance blocks in the documented order (no calendar promises):
1. A3.2 closure review: reconcile required interruption/boot/refusal/recovery
   cases, exact-candidate packaging/startup-rescue environment and operator flow.
   Identify a finite set of actual release blockers and explicitly unsupported
   claims; do not keep adding arbitrary cuts or declare universal power safety.
2. A3.3 and remaining A2: release-signing custody/verification/rotation/refusal,
   recovery trust and dependency patch ownership; current-candidate sleep/lock,
   authorization and outstanding input reliability. Development trust and fixed
   QA agents/keys are engineering facilities, not production approval.
3. A4: agree/freeze daily desktop/app scope; accessibility, scaling/hotplug/IME,
   comparable memory/response budgets, build/source/license/asset obligations,
   distribution provenance, installer/recovery instructions and support matrix.
   Current native test roots exclude Wine. Advertised Windows app support needs
   current-image, version-specific install/launch/open-save/uninstall/update
   qualification; old M11 results do not automatically apply. macOS compatibility
   and mobile support are not Beta promises.
4. A5: assemble one integrated internal Alpha candidate, rerun both QEMU
   architectures and all mandatory qemu-alpha gates on that exact identity.
   Bounded fixture reports cannot substitute for whole-candidate admission.
5. A6: representative Alpha use/longer soak/memory pressure/repeated upgrades and
   recovery; severity-based defect closure; qualify current x86 ThinkPad graphics,
   input, Wi-Fi/audio/suspend/persistence/install/recovery. Old M8 device results
   qualify their old image only. Ethernet remains untested without a cable.
6. B1 closed Beta: feature freeze, complete exact-candidate regressions, signed
   artifacts, support/recovery/issue-reporting guides and no unresolved release
   blockers; then B2 expands devices and responds to Beta feedback.

Hardware tracks: x86-beta requires current x86 hardware and Alpha feedback, while
ARM64 can remain explicitly experimental/QEMU-only. Lack of a physical ARM device
therefore need not block an x86-only Beta. dual-beta additionally requires actual
ARM64 device qualification. Neither track is currently admitted. QEMU cannot
certify real suspend, controller cache loss, drivers or arbitrary ARM SoCs.

No defensible percentage or Beta date yet: the integrated candidate, accepted
feature/support scope, trust work and Alpha feedback gates are not closed.
The next decision is the A3.2 closure review, followed by A3.3/remaining A2/A4,
not automatic repetition of another undifferentiated interruption test.
Source of gates: docs/Release-Readiness-Checklist.txt (A1..A6,B1..B2 tracks),
docs/A3-plan.txt, docs/A3.2-remaining-matrix.txt and dated verified evidence.
Historical document completion claims and old test dates do not pass new gates.
Physical ARM64 pending; USB unchanged. Macintosh HD2 holds engineering artifacts.
''')
check=Path('docs/Release-Readiness-Checklist.txt');text=check.read_text().replace('ZunoOS desktop release-readiness checklist — 19 November 2026','ZunoOS desktop release-readiness checklist — updated 22 November 2026 (baseline 19 November)',1);start=text.index('Current release decision:');end=text.index('Roadmap reconciliation',start)
text=text[:start]+"Current release decision: NOT READY for Alpha or Beta. Latest bounded engineering\ncheckpoint is A3.2-abtrial (22 November 2026), exact corrected updater/roots on\nx86-64 and ARM64 QEMU. Account/recovery/update progress below is candidate-scoped;\nfull A2/A3/A4 and Alpha feedback/production release gates remain OPEN. Physical\nARM64/current ThinkPad testing pending; old M8 qualifies only its old image.\nARM may remain experimental QEMU-only for x86-beta, never dual-beta. See\nBeta-Readiness-Status-2026-11-22.txt for the reconciled route. No mobile, USB\nrewrite, production-trust or release admission implied.\n\n"+text[end:];check.write_text(text)
docs=[beta]+[p for p in Path('docs').glob('A3.2-abtrial*.txt')]+[Path(n) for n in ['AGENTS.md','README.md','docs/milestones.md','docs/Release-Readiness-Checklist.txt','docs/A3-plan.txt','docs/A3.2-remaining-matrix.txt'] if Path(n).exists()]
source=list(Path('scripts').glob('*a32abtrial*'))+[]
source=[p for p in source if p.is_file()]
(E/'source-identity.json').write_text(json.dumps({'git_HEAD':subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip(),'uncommitted_snapshot':True,'source_sha256':{str(p):sha(p) for p in source}},indent=2)+'\n')
(E/'verified-results.json').write_text(json.dumps({'status':'verified bounded A3.2-abtrial authenticated trial interruption automatic fallback retry rollback','architectures':rows,'workflow_count':4,'healthy_starts':12,'unconfirmed_B_boot_attempts':2,'total_boot_selections':14,'actual_VM_stops':2,'full_image_readbacks':4,'physical_power_loss':False,'all_interruption_boundaries_closed':False,'Alpha_Beta_approved':False,'physical_ARM64':'pending','USB':'unchanged','default_growth_bytes':0,'document_sha256':{str(p):sha(p) for p in docs}},indent=2)+'\n')
print('ABTRIAL_BOUNDED_CHECKPOINT_VERIFIED')
