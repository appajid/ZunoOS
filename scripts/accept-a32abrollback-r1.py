from pathlib import Path
import json,hashlib,subprocess
E=Path('evidence/a3.2-abrollback-r1')
def read(n):return json.loads((E/n).read_text())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
rows={}
for a in ['arm64','amd64']:
 r=read(a+'-runtime-verification.json');assert r['result']=='verified' and r['healthy_starts']==4
 cut=read(a+'-cut-state.json');assert cut['A_selected_before_rollback_boot'] and cut['original_never_repaired_or_booted']
 state=read(a+'-resume-state.json');assert state['filesystem_clean_after_recovery'] and state['source_shadow_hash_unchanged'] and state['source_machine_id_unchanged']
 transition=read(a+'-receipt-transition.json');assert transition['ready_receipt_preserved']
 artifact=read(a+'-artifact-verification.json');assert artifact['original_cut_unchanged'] and len(artifact['images'])==2
 payload=read(a+'-payloads.json');assert payload['diff_paths']==['usr/lib/zunoos/abqa-agent'] and payload['default_growth_bytes']==0 and payload['existing_native_binaries_unchanged']
 env=dict(l.split('=',1) for l in (E/(a+'-resume-grubenv.txt')).read_text().splitlines());assert env=={'ORDER':'A B','A_OK':'1','A_TRY':'0','B_OK':'1','B_TRY':'0'}
 rows[a]={'runtime':r,'original':cut,'final_grubenv':env,'QA_growth_bytes':payload['QA_growth_bytes']}
images=read('image-identity.json');assert images['result']=='verified' and len(images['cases'])==4 and images['complete_B_proven_at_rollback_stop'] and images['B_unchanged_by_boot_and_rollback']
assert all(read('compiler-final-clean.json').values())
assert 'No errors were found' in (E/'compiler-container-check.txt').read_text()
assert read('visual-inspection.json')['result']=='verified'
assert 'ABREADY_HOST_AUDITS_PASS' in (E/'host-audits.log').read_text()
(E/'artifact-verification.json').write_text(json.dumps({'result':'verified','architectures':{a:read(a+'-artifact-verification.json') for a in rows},'full_image_readbacks':4,'slot_GPT_checks':4},indent=2)+'\n')
(E/'footprint.json').write_text(json.dumps({'default_root_growth_bytes':0,'new_default_services':0,'native_binaries_kernel_unchanged':True,'test_observer_modified_only':True,'QA_root_growth_bytes':{a:rows[a]['QA_growth_bytes'] for a in rows},'new_performance_benchmark':False},indent=2)+'\n')
report='''ZunoOS A3.2-abrollback — VERIFIED bounded rollback-selection interruption
22 November 2026

Scope: real QEMU stop/quit after a healthy updated B selects A with privileged
RAUC CLI mark-active other, stops RAUC, and explicitly syncs, before A reboot.
This is not physical power/cache-loss or a cut during boot-order writes.
Both x86-64 (TCG) and ARM64 (HVF, 4KiB profile), 1GiB RAM/two vCPUs/no NIC.
Kernel 7.3.4-zuno-m12 unchanged; physical ARM64 pending; USB unchanged.

Four VM workflows, eight healthy starts, two intentionally unclean VM stops.
Per ABI: initial A GUI/data checks; actual signed update A->B; B health and GUI
checks; real rollback selection/sync/hold; QMP stop/paused-status/quit. Freeze
cut.img0400, preserve unbooted/unrepaired after cut. Exact preboot SHA-verified
resume.img starts in a fresh QEMU process, boots A directly, then guest reboots A
and powers off cleanly. No second rollback
command or reinstall is needed after the interruption. All original hashes still
match after independent audits/readbacks; previous checkpoint images untouched.

Every healthy start checks current identity/shadow/updater/kernel and inactive
RAUC/worker MainPID0, current disk/recovery unlock alternation, old login rejection,
correct login, saved note, lock/wrong unlock refusal/correct unlock, logout and
cleanup. Full user-tree hashes/modes/ownership match across A, B and recovery.
No persistent app-data growth. Existing schema1 is shared; arbitrary schema or
application/database downgrade compatibility is not qualified by this result.

Independent original read-only ro,noload LUKS/state audits validate both current
keys, matching private header metadata, unchanged identity/shadow/note, ready
receipt and A-first boot order after rollback selection. No repair, replay or
boot on original cut images. Mounted recovery flag and read-only fsck outcomes
are recorded below, separate from clean-unmount claims. Final recovery audits
require fsck0, unchanged identity/shadow/full expected user files/mode/ownership,
current keys accepted/old keys refused, locked root/removed provisioning seeds,
empty app tree, same ready request receipt and absent staging bundle.

Four full image readbacks and four whole-slot/GPT checks pass. Primary/backup
GPT CRCs/disk and partition identities/geometry match original control. Entire
A slot is unchanged from accepted control. Complete newly development-signed
QA B payload is present at cut; whole B is unchanged after recovery and the later guest reboot.
Preparation compares complete regular-file/symlink inventories of accepted v2
against new v2 and permits only the fixed-command QA observer script change.
A root, existing native ELFs, updater, kernel, default root and services unchanged.
B keeps version ab-r1-v2; only observer's rollback pause differs. New bundle is
verified with the existing development public certificate, and actual RAUC
installation succeeds. It is an engineering fixture, not production signing.
No product binary fix or new default resident service required. Compressed QA B
root delta below; no new memory/speed benchmark claimed.

Compiler loops/SDK mounts cleared, root remounted read-only, clean shutdown and
stopped compiler QCOW check pass. Recovery/update screenshots manually inspected
on both architectures. Verified local source/evidence publication on Macintosh
HD2 excludes private credentials, signing keys and LUKS header backups. Craft
stayed clean-room; no native binary findings or access-mode change. Google Drive
remains closed over private fixtures. Attached document completed-milestone claims
remain ignored; repository evidence controls status.

Remaining: cuts during boot-order writes or trial-boot/health transitions, unsynced
and physical controller/cache loss, production trust/custody, full A3, A2 input/
sleep/authorization, current-build physical hardware and Alpha/Beta admission.
This checkpoint does not close those broader gates.
'''
for a,row in rows.items():
 c=row['original'];report+=f"\n{a}: original needs_recovery={c['needs_recovery']}; readonly fsck exit={c['readonly_fsck_exit']}; original GRUB={c['grubenv']}; QA root delta={row['QA_growth_bytes']} bytes relative preceding QA root.\n"
Path('docs/A3.2-abrollback-results.txt').write_text(report)
Path('docs/A3.2-abrollback-plan.txt').write_text('ZunoOS A3.2-abrollback — VERIFIED bounded checkpoint\n'+report.split('\n\n')[1]+'\nSee results and canonical evidence/a3.2-abrollback-r1/verified-results.json.\n')
Path('docs/A3.2-abrollback-operator-guide.txt').write_text('Preserve build/a32abrollback-r1-{arm64,amd64}/cut.img0400, never boot or repair after cut. resume.img is separate recovered frozen444. Keep QA B roots/signed bundles, unchanged A roots and all old fixtures/private backup sources. Cut is after real rollback A selection and QA sync, before A boot, not physical cache loss or interruption during activation writes. Privileged RAUC CLI, not end-user rollback GUI. Physical ARM64 pending; USB unchanged; full A3/Alpha/Beta open.\n')
Path('docs/A3.2-abrollback-reproduction.txt').write_text('Use guarded storage launcher and fresh exclusive output names. Clone accepted A3.2-ab control.img and unchanged root-v1. prepare-a32abrollback-r1.py rebuilds/signs QA v2 permitting only observer hold after rollback. sequence-a32abrollback-r1.py ARCH runs A/update B/rollback hold/real VM stop, then exact hashed recovery clone A/guest reboot A. final-a32abrollback-audits-r1.sh audits originals/final states read-only and cleanly stops compiler. verify-a32abrollback-runtime/artifacts and audit-a32abrollback-images verify log identities/credentials/data/full reads/slots/GPT. Inspect screenshots and stopped compiler container, accept then publish with checksum/member readbacks. Never overwrite or boot originals, print private inputs or publish headers/private keys.\n')
note='''

A3.2-abrollback post-rollback-selection interruption — 22 November 2026
Verified four QEMU workflows on x86-64/ARM64, eight healthy starts and two real
VM stops after healthy updated B selects A via privileged RAUC CLI, stops RAUC
and explicitly syncs, before A reboot. Originals frozen/unbooted/hash unchanged;
exact recovery clones boot A directly and guest reboot A, no second rollback/reinstall.
Identity/shadow/full user tree/ownership unchanged, same ready receipt, current
keys work/old keys refused. Two original readonly and two clean recovered state
and key audits, four full image reads and four GPT/whole-slot checks pass.
Entire A unchanged from accepted control; complete new signed QA B remains
unchanged across recovery. Only B observer script differs from old QA v2; native/
kernel/default roots/services unchanged, no product fix. Engineering development
trust only. HD2 build/a32abrollback-r1-*; canonical evidence/a3.2-abrollback-r1/
verified-results.json; local publication releases/A3.2-abrollback. Preserve all
originals, recovered copies, roots/bundles and private backups/old fixtures.
No during-activation-write, physical power/cache-loss, arbitrary schema downgrade,
full A3 or Alpha/Beta claim. Other trial/health/write interruption windows,
production trust/A2 input-sleep-authorization/current hardware remain open.
Physical ARM64 pending; USB unchanged; Google Drive remains closed.
'''
for n in ['AGENTS.md','README.md','docs/milestones.md','docs/Release-Readiness-Checklist.txt','docs/A3-plan.txt','docs/A3.2-remaining-matrix.txt']:
 p=Path(n)
 if not p.exists():continue
 with p.open('a') as f:f.write(note)
docs=[p for p in Path('docs').glob('A3.2-abrollback*.txt')]+[Path(n) for n in ['AGENTS.md','README.md','docs/milestones.md','docs/Release-Readiness-Checklist.txt','docs/A3-plan.txt','docs/A3.2-remaining-matrix.txt'] if Path(n).exists()]
source=list(Path('scripts').glob('*a32abrollback*'))+list(Path('tests/a32abrollback-r1').glob('*'))
source=[p for p in source if p.is_file()]
(E/'source-identity.json').write_text(json.dumps({'git_HEAD':subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip(),'uncommitted_snapshot':True,'source_sha256':{str(p):sha(p) for p in source}},indent=2)+'\n')
(E/'verified-results.json').write_text(json.dumps({'status':'verified bounded A3.2-abrollback post-rollback-selection interruption recovery reboot','architectures':rows,'workflow_count':4,'healthy_starts':8,'actual_VM_stops':2,'full_image_readbacks':4,'physical_power_loss':False,'all_interruption_boundaries_closed':False,'Alpha_Beta_approved':False,'physical_ARM64':'pending','USB':'unchanged','default_growth_bytes':0,'document_sha256':{str(p):sha(p) for p in docs}},indent=2)+'\n')
print('ABROLLBACK_BOUNDED_CHECKPOINT_VERIFIED')
