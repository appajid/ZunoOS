"""Replay the guarded variant evidence independently of the signed R3 checklist."""
from core06_guard import *
from f18_vm import strict_fsck
from datetime import datetime as Timestamp

need(arch=='both','review only')
records={}
trials=[]
files=set()
rows=[]
notes={'maple.txt':'Silver clouds over water','willow.txt':'Amber leaves in autumn'}
expected={'damaged':'digest','wrong':'slot-device','missing':'missing-verifier','short':'verifier-error'}
for cpu,label in [('arm64','ARM64'),('amd64','x86-64')]:
    src,ref=reference(cpu)
    jobs={}
    records[cpu]={}
    for stage in ('build','boot','fault'):
        job,v=inputs(stage,cpu)
        jobs[stage]=job
        records[cpu][stage]=v
        m=read(job/'serial.json')
        need(m['task']==job.name and not m['collisions'] and m['samples']>0 and m['status']==0,'serial record')
        trials.append(m)
        for path in job.rglob('*'):
            if path.is_file():
                need(path.resolve()==path and path.stat().st_size<16*2**20,'evidence file')
                files.add(path)
    b,c,f=[records[cpu][s] for s in ('build','boot','fault')]
    build=jobs['build']
    need(c['base']==f['base']==build.name and stable(scratch/build.name/cpu/'guard.qcow2')==b['disk'],'parent')
    need(b['recipe']==sha(scripts/'core06-guard-build.sh') and f['recipe']==sha(scripts/'core06-guard-faults.sh'),'recipes')
    body=policy.read_text().replace('@A_SHA@',ref['A']).replace('@B_SHA@',ref['B']).replace('@B_SIZE@',str(ref['size']))
    need(digest(body.encode())==b['guard']==sha(build/'verify-squashfs-root'),'policy pins')
    t=trace(build/'assembly.log',['/dev/vdb4: OK',ref['B']+'  -','ROOT_INPUTS_OK',
             'root/boot/zuno-initrd: OK','root/boot/zuno-initrd: OK','ir/scripts/zuno-root-verify: OK','GUARD_READY','F18_BUILD_RC=0'])
    strict_fsck(t,'ZUNOBOOT')
    used,capacity=map(int,re.search(r'ZUNOBOOT: .*?, (\d+)/(\d+) blocks',t).groups())
    need(used<capacity,'boot space')
    records[cpu]['boot_blocks']={'used':used,'total':capacity}
    need(b['assembly']==sha(build/'assembly.log') and f['fixtures']==sha(jobs['fault']/'fixtures.log'),'build logs')
    assembly=trace(jobs['fault']/'fixtures.log',['DAMAGED_OFFSET 1048576',*['GUARD_FAULT_READY_'+k for k in expected],'F18_BUILD_RC=0'])
    x,y=re.search(r'DAMAGED_OFFSET 1048576 ([0-9a-f]{2}) ([0-9a-f]{2})',assembly).groups()
    need(int(x,16)^int(y,16)==1,'one-bit test')
    need(set(c['valid'])==set('AB') and set(f['refused'])==set(expected),'coverage')
    def read_guest(path,proof,markers):
        text=trace(path,markers)
        need(proof['log']==sha(path) and not re.search(r'fsck.squashfs|SQUASHFS error|oom-kill|Out of memory|debug.shell|fsck not present',text),'guest log health')
        return text
    for slot,version,size in [('A','1.3.10',2**30),('B','1.3.19',ref['size'])]:
        v=c['valid'][slot]
        ui=jobs['boot']/cpu/('valid-'+slot)
        t=read_guest(ui/'boot.log',v,['GRUB_SELECT slot='+slot,'Running /scripts/local-premount',
            f'ZUNO_ROOT BEGIN slot={slot} bytes={size}',f'ZUNO_ROOT VERIFIED slot={slot} bytes={size} sha256='+ref[slot],
            'Running /scripts/local-bottom','Enter passphrase for ','M12_ENCRYPTED_STATE_UNLOCKED',
            'CONFIRM_MARKED slot='+slot,'HEALTHY slot='+slot+' version='+version,'root_ro=1',
            'LOGIN_ACTIVE','DOCUMENT_OPEN bytes=24','DOCUMENT_OPEN bytes=22','reboot: Power down'])
        need(t.count('GRUB_SELECT slot=')==t.count('ZUNO_ROOT VERIFIED')==1 and not re.search('ZUNO_ROOT REFUSED|ZUNO_ROOT BLOCKED',t),'clean boot')
        need(version+' | slot '+slot in (ui/'system.txt').read_text(),'version')
        for n,content in notes.items():
            need(digest(content.encode())==v['notes'][n]==baseline['checks'][cpu]['retry']['notes'][n] and
                 content in ' '.join((ui/n).read_text().split()),'saved data')
    for mode,reason in expected.items():
        proof=f['refused'][mode]
        refusal='ZUNO_ROOT REFUSED reason='+reason
        stop='ZUNO_ROOT BLOCKED before_mount=1'
        restart='reboot: Restarting system'
        seq=['GRUB_SELECT slot=B',refusal,stop,restart,'GRUB_SELECT slot=A']
        fallback=mode in ('wrong','damaged')
        seq+=['ZUNO_ROOT VERIFIED slot=A bytes=1073741824 sha256='+ref['A'],'Running /scripts/local-bottom','Enter passphrase for '] if fallback else [
              refusal,stop,restart,'NO_BOOTABLE_SLOT recovery_media_required=1']
        t=read_guest(jobs['fault']/cpu/(mode+'.log'),proof,seq)
        if mode=='short':need(t.count('GUARD_TEST_SHORT_READ_4096')==2,'reader short on A and B')
        refused=t.split('GRUB_SELECT slot=A')[0] if fallback else t
        need(t.count('ZUNO_ROOT BLOCKED')==t.count('ZUNO_ROOT REFUSED')==(1 if fallback else 2) and
             not re.search('Enter passphrase|local-bottom|ZUNO_ROOT VERIFIED|M12_BOOT_TRIAL',refused) and
             not re.search('LOGIN_ACTIVE|M12_ENCRYPTED_STATE_UNLOCKED|HEALTHY slot=|CONFIRM_MARKED',t),'failed slot advanced')
    rows.append(f"| {label} | [Build](../{build.name}/verified.json) | [2/2](../{jobs['boot'].name}/verified.json) | [4/4](../{jobs['fault'].name}/verified.json) | {sum(b['sizes'])/2**20:.2f} MiB | {100*used/capacity:.1f}% |")
    print(cpu,'two normal boots and four rejection cases reconciled')

trials.sort(key=lambda x:x['start'])
tasks=[x['task'] for x in trials]
extra=[]
for p in other.glob('slotr3guard*/serial.json'):
    if p.parent.name in tasks:continue
    m=read(p)
    need(m['status'] or m['collisions'],'unexpected success')
    extra.append(m)
    files.update([p,p.parent/'console.log'])
chron=sorted(trials+extra,key=lambda x:x['start'])
cutoff=read(reviewed/'serial.json')['end']
for m in chron:
    need(Timestamp.fromisoformat(cutoff)<Timestamp.fromisoformat(m['start'])<=Timestamp.fromisoformat(m['end']),'serial execution')
    cutoff=m['end']
exclusions='\n'.join(f"- [{m['task']}](../{m['task']}/console.log) · status {m['status']}, {len(m['collisions'])} detected overlaps." for m in extra)
report=f"""# CORE-06 · SquashFS boot integrity for the 1.3.19 R3 test pair

**Disposable QEMU variants passed on both architectures.** The signed Managed Alpha R3 package is unchanged. These results do not certify a new release. Physical ARM64 remains pending and Beta remains on hold.

| Profile | Preparation | Normal slot boots | Fault scenarios | Kernel + initramfs on ZUNOBOOT | Total boot blocks in use |
|---|---|---|---|---:|---:|
{chr(10).join(rows)}

## Change and scope

The [R3 review](../{reviewed.name}/Verified-results.md) identified 46 skipped checks in historical logs. Early userspace invoked fsck for a read-only SquashFS root without a matching helper. The disposable variant replaces only that installed root call. It does not suppress log output, set a global skip flag, change the other mount checks, or modify rescue media.

The builder verified the enrolled release-index CMS and selected each reference from the signed inventory. It compared the installed bytes to those references before preparing a boot copy. A and B have identical kernels and original initramfs within each guest architecture. A single kernel and rebuilt initramfs are loaded by GRUB from ZUNOBOOT, outside the two root partitions. The verifier and expected values reside in this boot copy.

The guard requires a read-only SquashFS mount, exactly one recognized RAUC slot, and its corresponding block device. Before the root mount and encrypted-state prompt, it streams the complete A partition (1 GiB) or the exact signed B payload length through SHA-256. Unused B partition padding is outside the signed payload. It requires the reader and digest tool to succeed and the digest to match. A refusal preserves GRUB's consumed trial flag and forces a reboot. No user credential is sent to negative trials.

## Results

Both profiles confirmed 1.3.10 A and 1.3.19 B, showed both expected note previews in native Files after login, and powered down cleanly. No guarded guest log contained the missing SquashFS helper warning. The temporary Linux assembly environment is independent of these guest logs.

| Injected fault on a fresh child | Verified result on both profiles |
|---|---|
| One bit flipped at byte 1,048,576 in B | Digest mismatch before mount. GRUB switched to A, A verified, then the disk unlock prompt appeared. |
| B device with A selected in the kernel arguments | Slot and device mismatch refused before mount. A verified on the next boot and reached the unlock prompt. |
| Hash executable absent | Neither root was admitted. GRUB requested recovery media. |
| Reader stopped early with a nonzero exit | Both attempts were refused. GRUB requested recovery media. |

Fallback checks stop at the verified A unlock prompt. Normal login, file access and shutdown are checked separately. No negative case opened the encrypted state.

## Release boundaries

This tests accidental damage and slot mismatches against pinned values for this exact pair. The pins originate in a signed inventory, but the new boot files and GRUB configuration are test artifacts. An attacker able to replace those files is outside this test. A one-time read cannot detect later modifications. A full scan adds boot I/O. Workflow durations include UI automation and are not boot benchmarks.

Before promotion, authenticate and protect the boot chain, design power-safe pin updates and rollback for new slot contents, and budget boot partition space and startup time. The ARM64 boot partition in particular has limited remaining capacity. Repeat the controls on a newly signed candidate and verify low-space handling, revoked test signer refusal and independent review. No production signing, deployment or physical testing occurred.

## Traceability

- Signed source index SHA-256 · {ipin}
- Detached CMS SHA-256 · {cpin}
- [Audit JSON](audit.json) · full per-slot digests, tool identities, timing scope, attempts and serialized intervals.
- [Evidence checksums](SHA256SUMS) · receipts, logs, screenshots and verifier source snapshots.
- Six contributing serial jobs had no detected collisions. [Review execution](serial.json) is recorded when the queue completes. The queue samples processes and holds the shared lock.

### Excluded attempts

The initial ARM64 builder lacked readelf. A byte-for-byte comparison replaced that dependency and a fresh overlay repeated the build. Failed attempts are retained separately.

{exclusions}
"""
write(out/'Verified-results.md',report)
source_files=[policy,*[scripts/k for k in ('core06-guard-build.sh','core06-guard-faults.sh','core06_guard.py',
              'f18_slotr3guardbuild.py','f18_slotr3guardboot.py','f18_slotr3guardfault.py','f18_slotr3guardreview.py','f18_queue.py')]]
(out/'source').mkdir()
for path in source_files:
    copy=out/'source'/path.name
    write(copy,path.read_text())
    need(sha(copy)==sha(path),'source copy')
    files.add(copy)
write(out/'audit.json',dict(source_index=ipin,source_cms=cpin,policy=sha(policy),records=records,execution=trials,
        excluded=extra,variant=True,physical_arm64='pending',release=False))
files.update([out/'Verified-results.md',out/'audit.json'])
write(out/'SHA256SUMS',''.join(f'{sha(f)}  {os.path.relpath(f,out)}\n' for f in sorted(files)))
for line in (out/'SHA256SUMS').read_text().splitlines():
    need(sha(out/line[66:])==line[:64],'evidence readback')
done(report=sha(out/'Verified-results.md'),audit=sha(out/'audit.json'),checksums=sha(out/'SHA256SUMS'),
     checked=len(files),tasks=tasks,boots=4,refusals=8)
print('PASS guarded R3 variants, 4 clean boots, 8 negative cases and',len(files),'checksums')
