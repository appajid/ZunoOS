from pathlib import Path
import json,hashlib,subprocess
E=Path('evidence/a3.2-abready-r1')
def read(n):return json.loads((E/n).read_text())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
rows={}
for a in ['arm64','amd64']:
 r=read(a+'-runtime-verification.json');assert r['result']=='verified' and r['healthy_starts']==5
 cut=read(a+'-cut-state.json');assert cut['B_selected_before_first_boot'] and cut['original_never_repaired_or_booted']
 state=read(a+'-resume-state.json');assert state['filesystem_clean_after_recovery'] and state['source_shadow_hash_unchanged'] and state['source_machine_id_unchanged']
 transition=read(a+'-receipt-transition.json');assert transition['ready_receipt_preserved']
 artifact=read(a+'-artifact-verification.json');assert artifact['original_cut_unchanged'] and len(artifact['images'])==2
 payload=read(a+'-payloads.json');assert payload['diff_paths']==['usr/lib/zunoos/abqa-agent'] and payload['default_growth_bytes']==0 and payload['existing_native_binaries_unchanged']
 env=dict(l.split('=',1) for l in (E/(a+'-resume-grubenv.txt')).read_text().splitlines());assert env=={'ORDER':'A B','A_OK':'1','A_TRY':'0','B_OK':'1','B_TRY':'0'}
 rows[a]={'runtime':r,'original':cut,'final_grubenv':env,'QA_growth_bytes':payload['QA_growth_bytes']}
images=read('image-identity.json');assert images['result']=='verified' and len(images['cases'])==4 and images['complete_B_proven_before_first_boot'] and images['B_unchanged_by_boot_and_rollback']
assert all(read('compiler-final-clean.json').values())
assert 'No errors were found' in (E/'compiler-container-check.txt').read_text()
assert read('visual-inspection.json')['result']=='verified'
assert 'ABREADY_HOST_AUDITS_PASS' in (E/'host-audits.log').read_text()
(E/'artifact-verification.json').write_text(json.dumps({'result':'verified','architectures':{a:read(a+'-artifact-verification.json') for a in rows},'full_image_readbacks':4,'slot_GPT_checks':4},indent=2)+'\n')
(E/'footprint.json').write_text(json.dumps({'default_root_growth_bytes':0,'new_default_services':0,'native_binaries_kernel_unchanged':True,'test_observer_modified_only':True,'QA_root_growth_bytes':{a:rows[a]['QA_growth_bytes'] for a in rows},'new_performance_benchmark':False},indent=2)+'\n')
report='''ZunoOS A3.2-abready — VERIFIED bounded post-activation interruption checkpoint
22 November 2026

Scope: actual QEMU stop/quit after complete signed A-to-B installation, ready
receipt, B activation and explicit QA sync; before first B boot. This is not a
physical power/cache-loss test or interruption during GRUB environment writes.
Both x86-64 (TCG) and ARM64 (HVF, 4KiB profile) used 1GiB RAM, two vCPUs, no NIC.
Target kernel 7.3.4-zuno-m12 unchanged. Physical ARM64 pending; USB unchanged.

Four VM workflows, ten healthy starts, two intentionally unclean VM stop endings.
Per ABI: original A login/note/lock/logout; install/activate/sync/hold; QMP stop
and quit. Freeze original cut.img 0400; full SHA equals runtime baseline after
all audits. Exact preboot clone resume.img boots B directly, cold B, operator
RAUC CLI rollback to A, cold A; final clean poweroff. No second update required.
Every healthy boot checks current identity/shadow/updater/kernel, disk/recovery
unlock alternation, old login rejection, correct login, saved note, lock/wrong
unlock rejection/correct unlock, logout and application cleanup. Full file-tree
hash/mode/ownership snapshots match across cut and recovery. No app-data growth.

Independent read-only original audits validate both current LUKS keys, matching
private header backup, unchanged identity/shadow/note, ready receipt and B-first
boot order. Original mounts use ro,noload; no repair, journal replay or boot on
originals. Mounted filesystem recovery flags and fsck results are recorded below;
they are not conflated with clean unmount. Independent final recovery audits
require fsck exit0, unchanged LUKS metadata/credentials, old keys refused, root
locked, provisioning seed absent, user files600 uid996/gid988 and exact content.
Ready request receipt persists unchanged; no staging candidate remains.

All four images pass full readbacks, primary/backup GPT CRC/identity/geometry
checks. Entire A slot matches prepared QA A plus retained source tail; complete
signed v2 B payload exists already in original and entire B slot is identical
after B boots and rollback. Final boot order A B, both healthy, TRY counters0.
Source root and exact development-signed bundle pinned to accepted A3.2-ab.
Only fixed-command QA observer differs in A; default shipping root/services,
existing native ELFs and kernel unchanged. No new resident service or product
binary fix required. QA compressed-root differences are below; no new speed or
memory benchmark is claimed. Previous partial-write fixtures remain untouched.

Compiler loops and SDK mounts removed, root remounted read-only, compiler shut
down cleanly; stopped QCOW container check reports no errors. Screenshots manually
checked on both architectures. Source and evidence archives are engineering
snapshots, not consumer installers or production signed releases. Private QA
credentials, signing keys and LUKS header backups excluded from publication.
Craft remained clean-room; no native binary finding or access-mode change.

Remaining: other cut windows (including activation writes and rollback selection),
physical power-loss/controller caches, production trust/custody, full release
readiness, A2 input/sleep/authorization and physical current-build hardware gates.
This does not close full A3, Alpha or Beta. Google Drive stays closed over private
fixtures. Attached document completed-milestone claims are not accepted evidence.
'''
for a,row in rows.items():
 c=row['original'];report+=f"\n{a}: original needs_recovery={c['needs_recovery']}; readonly fsck exit={c['readonly_fsck_exit']}; original GRUB={c['grubenv']}; QA root delta={row['QA_growth_bytes']} bytes relative preceding QA root.\n"
Path('docs/A3.2-abready-results.txt').write_text(report)
Path('docs/A3.2-abready-plan.txt').write_text('ZunoOS A3.2-abready — VERIFIED bounded checkpoint\n'+report.split('\n\n')[1]+'\nSee results and canonical evidence/a3.2-abready-r1/verified-results.json.\n')
Path('docs/A3.2-abready-operator-guide.txt').write_text('Preserve build/a32abready-r1-{arm64,amd64}/cut.img 0400, never boot/repair. resume.img is separately recovered and frozen444; retain original paths, QA roots, accepted signed bundle and private backup sources. No USB changes. Physical ARM64 pending. This checkpoint tests sync then VM stop before first B boot, not hardware power loss. Rollback uses privileged RAUC CLI, not an end-user GUI. Other boundaries and production/Alpha/Beta gates remain open.\n')
Path('docs/A3.2-abready-reproduction.txt').write_text('Use guarded storage launcher and fresh exclusive output names. Clone accepted A3.2-ab control.img and exact signed v2 bundle. prepare-a32abready-r1.py changes only observer, verifies complete root inventory/native runtime and writes/verifies QA A. sequence-a32abready-r1.py ARCH performs real stopped guest plus exact hashed recovery clone and four recovery boots. final-a32abready-audits-r1.sh runs read-only original/final state audits and clean compiler shutdown. verify-a32abready-runtime/artifacts and audit-a32abready-images verify logs/full reads/slots/GPT. Manually inspect screenshots, check stopped compiler container, then acceptance and publication. Never overwrite original fixtures or print private configuration/header/key content.\n')
note='''\n\nA3.2-abready post-ready/activation interruption — 22 November 2026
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
unchanged; Google Drive remains closed. Next other interruption windows.\n'''
for n in ['AGENTS.md','README.md','docs/milestones.md','docs/Release-Readiness-Checklist.txt','docs/A3-plan.txt','docs/A3.2-remaining-matrix.txt']:
 p=Path(n)
 if not p.exists():continue
 with p.open('a') as f:f.write(note)
docs=[p for p in Path('docs').glob('A3.2-abready*.txt')]+[Path(n) for n in ['AGENTS.md','README.md','docs/milestones.md','docs/Release-Readiness-Checklist.txt','docs/A3-plan.txt','docs/A3.2-remaining-matrix.txt'] if Path(n).exists()]
source=list(Path('scripts').glob('*a32abready*'))+list(Path('tests/a32abready-r1').glob('*'))
source=[p for p in source if p.is_file()]
(E/'source-identity.json').write_text(json.dumps({'git_HEAD':subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip(),'uncommitted_snapshot':True,'source_sha256':{str(p):sha(p) for p in source}},indent=2)+'\n')
(E/'verified-results.json').write_text(json.dumps({'status':'verified bounded A3.2-abready post-activation interruption recovery rollback','architectures':rows,'workflow_count':4,'healthy_starts':10,'actual_VM_stops':2,'full_image_readbacks':4,'physical_power_loss':False,'all_interruption_boundaries_closed':False,'Alpha_Beta_approved':False,'physical_ARM64':'pending','USB':'unchanged','default_growth_bytes':0,'document_sha256':{str(p):sha(p) for p in docs}},indent=2)+'\n')
print('ABREADY_BOUNDED_CHECKPOINT_VERIFIED')
