"""Independently reconcile signed R3 control runs. Execute inside the isolated queue."""
from core06_r3_index import *
from datetime import datetime
from f18_desktop import boot

need(arch=='both' and task.startswith('slotr3livecontrolaudit-'),'R3 combined control audit')
sig,cpin=authenticate_r3()
doc=json.loads(blob,object_pairs_hook=verify['parse_object'])
checked=good('slotr3cmsaudit','both')/'verified.json'
need(doc['candidate']==cid and read(checked)['index']==ipin and read(checked)['cms']==cpin,'signed identity')
checks={a['path']:a['sha256'] for a in doc['artifacts']}
inventory=r3/'inventory/source-inventory.json'
need(sha(inventory)==checks['inventory/source-inventory.json']==doc['source_inventory_sha256'],'R3 inventory')
inv=read(inventory)['architectures']
summary=good('slotr3livesummary','both')/'verification.json'
need(sha(summary)=='e42fb672410809401524babbf93984170589cd3e5f537bd140ef90317d274bf0','approved install')
reference=read(summary)['results']
before=good('slotr3liverestoreaudit','both')
cutoff=read(before/'serial.json')['end']
files={index_path,sigpath,summary,inventory,checked,before/'serial.json'}
records={}
intervals=[]
skipped=[]
notes={'maple.txt':'Silver clouds over water','willow.txt':'Amber leaves in autumn'}
refusals=dict(FOREIGN='cms-chain-signature-time-crl',WRONG_ARCH='architecture-domain-role',
              DAMAGED='child-verification',CLOCK='unusable-clock',STALE_CRL='cms-chain-signature-time-crl')
for cpu in ('arm64','amd64'):
    clean=good('slotr3liveclean',cpu)
    c=read(clean/'verified.json')
    files.add(clean/'verified.json')
    ref=inv[cpu]
    man=ref['update']['manifest_sha256']
    bundle=checks[update(cpu)]
    need(c==reference[cpu]['clean'] and c['notes']=={n:digest(v.encode()) for n,v in notes.items()}
         and c['initial_A']['partition_sha256']==ref['rescue']['slot_a_partition_sha256']
         and stable(scratch/clean.name/cpu/'cold.qcow2')==c['disk'],'original clean seed')
    jobs={}
    records[cpu]={}
    keys=read(scripts.parent/'config/c2-credentials.local.json')[cpu]
    for step in ('reject','cut'):
        job=good('slotr3live'+step,cpu)
        jobs[step]=job/cpu
        m=read(job/'serial.json')
        need(m['task']==job.name and m['samples']>0 and not m['collisions'] and m['status']==0,'isolated '+job.name)
        intervals.append(m)
        rec=read(job/'verified.json')
        records[cpu][step]=rec
        need(rec['index']==ipin and rec['cms']==cpin and rec['candidate']==cid and rec['arch']==cpu
             and rec['parent']==clean.name and rec['source_disk']==c['disk'] and rec['expected_notes']==c['notes']
             and rec['rescue']==checks[media(cpu)] and rec['update_sha256']==rec['bundle']==bundle
             and rec['signature']==ref['rescue']['cms_sha256'] and rec['binding']==c['binding']
             and not rec['release'] and rec['physical_arm64']=='pending','trial provenance')
        disk=scratch/job.name/cpu/('reject.qcow2' if step=='reject' else 'recovered.qcow2')
        need(stable(disk)==rec['disk'],'unchanged trial')
        paths=[p for p in job.rglob('*') if p.is_file()]
        need(all(p.resolve()==p and p.stat().st_size<32*2**20 for p in paths),'small local evidence only')
        files.update(paths)
        logs={}
        for p in paths:
            if p.suffix!='.log':continue
            t=trace(p,[])
            if 'fsck.squashfs not found' in t:
                need('fsck: fsck.squashfs not found; ignore /dev/vda4' in t and p.name in ('control.log','boot.log'),
                     'unexpected skipped helper')
                skipped.append(str(p.relative_to(other)))
            need(not re.search(r'Memory cgroup out of memory|Killed process|oom-kill|SQUASHFS error|worker query timed out',t),'runtime fault')
            need(not any(v.encode() in p.read_bytes() for v in keys.values()),'credential in log')
            if p.name!='console.log':logs[str(p.relative_to(job))]=sha(p)
        need(logs==rec['transcripts'],'all transcripts')
        inst=trace(job/cpu/step/'instrument.log',['ZUNO_RESCUE_FS VERIFIED device=/dev/vda3 passes=5',
                'ZUNO_RESCUE_READY arch='+cpu,'STEP_RC=0','reboot: Power down'])
        strict_fsck(inst,'C2ROOT')
    j=records[cpu]['reject']
    path=jobs['reject']/'reject/control.log'
    other_cpu=next(a for a in arches if a!=cpu)
    need(j['control']==sha(path) and j['refused']==refusals and j['mode_0400_refused'] and j['approved_manifest']==man
         and j['inputs']['managed-alpha-update.raucb']==bundle and j['inputs']['wrong-arch.raucb']==checks[update(other_cpu)]
         and len(set(j['inputs'].values()))==4,'refusal inputs')
    valid='ZUNO_TRUST VERIFIED manifest_sha256='+man+' payload_verity=1'
    seq=['HEALTHY slot=A version=1.3.10','GRUB_ORIGINAL_RESTORED']
    for label,reason in refusals.items():
        if label in ('CLOCK','STALE_CRL'):seq.append('RC2_TRUST_SET_'+label+'_EXIT=0')
        seq+=['INSTALL_WORKER_BEGIN active=A','ZUNO_TRUST REFUSED '+reason,'TRUST_REFUSED inactive_slot_untouched=1',
              'RC2_TRUST_'+label+'_EXIT=1','RC2_TRUST_CLEAN_'+label+'_EXIT=0']
    t=trace(path,seq+['RC2_TRUST_RESET_EXIT=0','400 0 1','ZUNO_TRUST REFUSED staged-file',
                      'RC2_TRUST_WRONG_MODE_EXIT=2','600 0 1',valid,'RC2_TRUST_VALID_EXIT=0','/dev/vda4: OK','/dev/vda5: OK',
                      '/boot-state/grub/grubenv: OK','reboot: Power down'])
    need(t.count('TRUST_REFUSED inactive_slot_untouched=1')==5 and t.count('INSTALL_WORKER_BEGIN')==5
         and t.count('ZUNO_TRUST VERIFIED')==1 and not re.search('INSTALL_WORKER_COMPLETE|Copying image to rootfs',t),'no write')
    for filename in notes:need(t.count('/state/zuno-user/'+filename+': OK')==2,'refusal file '+filename)
    k=records[cpu]['cut']
    need(c['initial_A']['partition_sha256']+'  /dev/vda4' in t
         and k['initial_B']['partition_sha256']+'  /dev/vda5' in t,'refusal disk baseline')
    path=jobs['cut']/'cut/control.log'
    t=trace(path,['HEALTHY slot=A version=1.3.10','GRUB_ORIGINAL_RESTORED','OLD_BLOCKS',valid,
                  '50% Copying image to rootfs.1','CUT_BLOCKS',' A pending','ORDER=A B','PARTIAL_B_VERIFIED'])
    need(k['manifest']==man and k['cut_log']==sha(path) and not re.search(
         r'INSTALL_WORKER_COMPLETE|Copying image to rootfs.1 done|reboot: Power down',t),'interrupted worker')
    for filename in notes:need('/state/zuno-user/'+filename+': OK' in t,'pre-cut file '+filename)
    for prefix,field in [('OLD_BLOCKS','before'),('CUT_BLOCKS','after')]:
        need(prefix+' '+' '.join(k[field]) in t,'guest sample')
    need(k['before'][0]!=k['after'][0] and k['after']==[k['target'][0],k['before'][1]] and k['after'][1]!=k['target'][1]
         and k['recovered_A']==c['initial_A'] and c['initial_A']['partition_sha256']+'  /dev/vda4' in t
         and k['partial_B']['prefix_sha256'] not in (ref['root_sha256'],k['initial_B']['prefix_sha256'])
         and k['recovered_B_unchanged'] and k['notes']==c['notes'],'partial persisted B and original A')
    ui=jobs['cut']/'recovered'
    boot(ui,'A','1.3.10',['DOCUMENT_OPEN bytes=24','DOCUMENT_OPEN bytes=22'])
    for filename,content in notes.items():
        need(content in ' '.join((ui/filename).read_text().split()),'visible file '+filename)
    print('Reconciled',cpu,'refusal and cut evidence')
intervals.sort(key=lambda e:e['start'])
tasks=[m['task'] for m in intervals]
need(tasks==[good('slotr3live'+step,cpu).name for step in ('reject','cut') for cpu in ('arm64','amd64')],'queue order')
excluded=sorted(p for p in other.iterdir() if re.fullmatch(r'slotr3live(reject|cut)-(arm64|amd64)-[0-9]+',p.name) and p.name not in tasks)
attempts=[]
for p in excluded:
    m=read(p/'serial.json')
    need(m['status'] or m['collisions'],'extra successful trial')
    attempts.append(m)
    files.update(p.rglob('*.log'))
    files.add(p/'serial.json')
for m in sorted(intervals+attempts,key=lambda e:e['start']):
    need(datetime.fromisoformat(cutoff)<datetime.fromisoformat(m['start'])<datetime.fromisoformat(m['end']),'serial intervals')
    cutoff=m['end']
need(frozen_r3()==(frozen,pins) and authenticate_r3()==(sig,cpin),'release unchanged')
rows='\n'.join(f"| [{m['task']}](../{m['task']}/verified.json) | {m['start'][:19].replace('T',' ')} | {m['end'][11:19]} | {m['samples']} | 0 |" for m in intervals)
root_rows='\n'.join(f"| {label} | {records[cpu]['cut']['recovered_A']['partition_sha256']} | {records[cpu]['cut']['partial_B']['partition_sha256']} |" for cpu,label in [('arm64','ARM64'),('amd64','x86-64')])
history=[]
for p in excluded:
    msg='Excluded attempt. See the preserved console and serial records.'
    if 'ValueError: unexpected install' in (p/'console.log').read_text():
        msg=('The first harness assertion treated the start of trust verification as an installation. '
             'The corrected check requires five worker starts paired with five refusals, no copying or completion, '
             'and unchanged disk and boot hashes. A fresh guest repeated the entire run.')
    history.append(f"- [{p.name}](../{p.name}/console.log) · {msg}")
report=f"""# CORE-06 · Interrupted updates and rejection of invalid updates

**Signed ZunoOS 1.3.19 R3 Managed Alpha** · 4 of 4 QEMU checks passed. Physical ARM64 testing remains pending. Beta admission remains open.

| Target | Invalid update handling | Interrupted update |
|---|---|---|
| ARM64 QEMU | 5 refusals, permissions check and valid control passed | A recovered and both notes reopened |
| x86-64 QEMU | 5 refusals, permissions check and valid control passed | A recovered and both notes reopened |

Each trial started from a fresh overlay of its clean R3 installer’s 1.3.10 slot A. The target was signed 1.3.19 on B. The release index, CMS, inventory and architecture-specific media were checked before use. The signed rescue environment checked C2ROOT in five passes and enabled a temporary test console on the child. The original GRUB configuration was restored before testing. All large fixtures stayed on Seagate.

## Invalid updates

The guest updater rejected an untrusted signing chain, the other architecture’s signed bundle, a one-byte payload change, an unusable clock and a clock advanced beyond CRL validity. No rejected candidate remained staged. A separate verifier check rejected staged mode 0400. With time restored and mode 0600 the intended signed manifest and payload verified. Both root partitions, GRUB environment and both synthetic notes matched their original SHA-256 values after the sequence.

## Interrupted write

The guest accepted the signed bundle. At the 50% copy progress message, the test paused RAUC, synced the guest and terminated only that disposable QEMU process. The first 4 KiB block matched the target and a block near 95% still matched the original. The update was pending and A remained first in boot order. The progress message marks the trigger, not a measured percentage of bytes written.

A normal cold boot selected 1.3.10 A, reached login and opened maple.txt and willow.txt in native Files. The previews matched “Silver clouds over water” and “Amber leaves in autumn”. The full A hash matched the clean installation. The incomplete B payload differed from both the original and the signed target. Its partition hash stayed unchanged across recovery.

| Target | Recovered A SHA-256 | Incomplete B SHA-256 |
|---|---|---|
{root_rows}

## Execution

| Trial | Start (IST) | End (IST) | Process samples | Observed overlaps |
|---|---|---|---|---|
{rows}

### Excluded attempts

{chr(10).join(history) or 'None.'}

## Scope and reproducibility

**Filesystem warning remains open.** In {len(skipped)} accepted guest logs, the early boot fsck utility skipped the read-only SquashFS root on /dev/vda4 because fsck.squashfs was unavailable. This is a skipped check. The independent partition comparisons establish byte integrity for this test. The four separate rescue checks on /dev/vda3 completed all five e2fsck passes. No “File system check failed” diagnostic was accepted.

This controlled interruption tests an incomplete write before slot activation. It does not simulate loss of unsynced writes or hardware power failure. The test uses the installed updater through a guest console. It does not qualify every possible interruption point, certificate revocation or a desktop picker retry. The earlier R2 ARM64 memory failure remains separate. No signed image was modified or deployed.

Release index SHA-256 — {ipin}

CMS SHA-256 — {cpin}

[Detailed results](verification.json) · [Evidence checksums](SHA256SUMS)
"""
write(out/'Verified-results.md',report)
write(out/'verification.json',dict(candidate=cid,index=ipin,cms=cpin,results=records,execution=intervals,
      excluded=attempts,squashfs_helper_skipped=skipped,release=False,physical_arm64='pending'))
files.update([out/'verification.json',out/'Verified-results.md'])
sums={os.path.relpath(p,out):sha(p) for p in files}
write(out/'SHA256SUMS',''.join(f'{h}  {n}\n' for n,h in sorted(sums.items())))
lines=(out/'SHA256SUMS').read_text().splitlines()
need(len(lines)==len(files) and all(sha(out/line[66:])==line[:64] for line in lines),'evidence readback')
write(out/'verified.json',dict(index=ipin,cms=cpin,candidate=cid,release=False,report=sha(out/'Verified-results.md'),
      tasks=tasks,checked=len(files),checksums=sha(out/'SHA256SUMS'),physical_arm64='pending'))
print('PASS',len(files),'checksums and four signed R3 control runs')
