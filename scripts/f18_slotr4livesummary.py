"""Reconcile signed release install, desktop picker, rollback and native Files observations."""
from core06_r4_index import *
from datetime import datetime
need(arch=='both','combined audit')
dest=out
sig,cpin=authenticate_r4()
doc=json.loads(blob,object_pairs_hook=verify['parse_object'])
cms_audit=good('slotr4cmsaudit','both')
anchor=read(cms_audit/'verified.json')
need(cpin==anchor['cms'] and ipin==anchor['index'] and doc['candidate']==cid and anchor['coverage']==8,'signed R4')
checks={a['path']:a['sha256'] for a in doc['artifacts']}
need(sha(r4/'inventory/source-inventory.json')==checks['inventory/source-inventory.json'],'inventory digest')
inventory=read(r4/'inventory/source-inventory.json')['architectures']
accepted=[]
intervals=[]
files=[]
results={}
for cpu in arches:
    auth=read(good('slotr4cms',cpu)/'verified.json')
    need(auth['cms']==cpin and auth['release_index']==ipin and auth['accepted'] and auth['altered_refused'],'CMS evidence')
    stages=['slotr4live'+x for x in ('clean','picker','revert')]
    group=[good(stage,cpu) for stage in stages]
    c,p,r=[read(job/'verified.json') for job in group]
    need(p['parent']==group[0].name and r['parent']==group[1].name,'paths')
    need(c['binding']==p['binding']==r['binding'] and c['fresh'] and c['fsck_passes']==[5,5] and c['export_bytes']==9332326400,'binding')
    evidence=inventory[cpu]['rescue']['boot_integrity']
    m=r4_job('make',cpu)[1]
    roots=m['reference']
    policy_bytes=policy.read_text().replace('@A_SHA@',roots['A']).replace('@B_SHA@',roots['B']).replace('@B_SIZE@',str(roots['size'])).encode()
    need(m['policy']==sha(policy) and digest(policy_bytes)==evidence['verifier_sha256']==m['guard'],'rendered verifier')
    for phase,h in c['logs'].items():
        need(sha(group[0]/cpu/(phase+'.log'))==h,'installer evidence digest')
    t=(group[0]/cpu/'install.log').read_text()
    need(t.count('BINDING_CREATED sha256=')==1 and c['binding']+'  installed.binding' in t and 'FULL_EXPORT_MATCH' in t,'binding readback')
    need(c['initial_A']['partition_sha256']==inventory[cpu]['rescue']['slot_a_partition_sha256']
         and c['initial_A']==p['initial_A'] and c['notes']==p['notes']==r['notes'],'signed baseline')
    need(p['initial_A']==r['restored_A'] and p['confirmed_B']==r['retained_B'] and r['picker_review_cancel'],'rollback')
    need(p['manifest']==inventory[cpu]['update']['manifest_sha256'] and p['bundle']==checks[update(cpu)] and
         p['confirmed_B']['prefix_sha256']==inventory[cpu]['root_sha256'],'update')
    need(c['desktop']==r['desktop']=='1.3.10 A' and p['desktop']=='1.3.19 B','desktop versions')
    for job,record,view in zip(group,(c,p,r),('cold','read-files','files-A')):
        need(record['cms']==cpin and record['index']==ipin and record['arch']==cpu and record['rescue']==checks[media(cpu)],'R4 lineage')
        need(record['physical_arm64']=='pending' and not record['release'] and record['candidate']==cid
             and record['update_sha256']==checks[update(cpu)] and record['signature']==inventory[cpu]['rescue']['cms_sha256'],'QEMU scope')
        for name,h in record['transcripts'].items():need(sha(job/name)==h,'original guest logs')
        expected={'cold':{'seed/boot.log':'A','cold/boot.log':'A'},
                  'read-files':{'first-update/boot.log':'A','first-update-B/boot.log':'B','read-files/boot.log':'B'},
                  'files-A':{'operator/control.log':'B','restored/boot.log':'A','files-A/boot.log':'A'}}[view]
        need(set(record['verified_boots'])==set(expected),'boot coverage')
        for rel,slot in expected.items():
            log=job/cpu/rel
            size=2**30 if slot=='A' else roots['size']
            text=log.read_text(errors='replace')
            marker=f'ZUNO_ROOT VERIFIED slot={slot} bytes={size} sha256={roots[slot]}'
            need(sha(log)==record['verified_boots'][rel] and text.count(marker)==text.count('ZUNO_ROOT VERIFIED')==1
                 and text.index(marker)<text.index('Running /scripts/local-bottom')<text.index('HEALTHY slot='+slot),'root verification')
        disk=scratch/job.name/cpu/(view+'.qcow2')
        need(stable(disk)==record['disk'],'disk identity')
        subprocess.run(['qemu-img','check','-q','-f','qcow2',disk],check=True)
        for name,text in [('maple.txt','Silver clouds over water'),('willow.txt','Amber leaves in autumn')]:
            preview=' '.join((job/cpu/view/name).read_text().split())
            need(text in preview and digest(text.encode())==record['notes'][name],'visible note')
        for path in job.rglob('*'):
            if not path.is_file():continue
            need(path.resolve()==path and path.stat().st_size<32*2**20,'local evidence files only')
            files.append(path)
            if path.suffix=='.log':
                need(not re.search(r'fsck[.]squashfs|ZUNO_ROOT REFUSED|ZUNO_ROOT BLOCKED|Kernel panic|Oops:|I/O error|File system check failed|fsck exited|EXT4-fs error|SQUASHFS error|HEALTH_FAILED|oom-kill|worker query timed out|ZUNO_RESCUE.*REFUSED',path.read_text(errors='replace')),'fault '+str(path))
        meta=read(job/'serial.json')
        need(meta['task']==job.name and meta['samples']>0 and not meta['status'] and not meta['collisions'],'isolated stage')
        intervals.append(meta)
        accepted.append(job.name)
    results[cpu]=dict(clean=c,picker=p,rollback=r)
intervals.sort(key=lambda m:m['start'])
need(all(datetime.fromisoformat(a['end'])<datetime.fromisoformat(b['start']) for a,b in zip(intervals,intervals[1:])),'serialized sequence')
other_runs=[j.name for j in other.iterdir() if re.fullmatch(r'slotr4live(clean|picker|revert)-(arm64|amd64)-[0-9]+',j.name) and j.name not in accepted]
need(results['amd64']['clean']['binding']!=results['arm64']['clean']['binding'],'distinct recovery records')
need(read(cms_audit/'serial.json')['end']<intervals[0]['start'] and frozen_r4()==(frozen,pins)
     and sigpath.read_bytes()==sig,'final custody check')
failed=other/'slotr4liveclean-amd64-1'
stop=failed/'amd64/install.log'
need('M12_INSTALL_REFUSED /usr/sbin/tune2fs failed (exit status: 1)' in stop.read_text() and
     'BINDING_CREATED' not in stop.read_text(),'original refusal')
extra=[]
for name in other_runs:
    d=other/name
    rec=read(d/'serial.json')
    need(rec['status'] or rec['collisions'],'excluded stage')
    extra.append(rec)
    files.extend([d/'serial.json',d/'console.log'])
files.append(stop)
probe=good('slotr4liveprobe','amd64')
diagnostic=read(probe/'verified.json')
need(diagnostic['cms']==cpin and diagnostic['index']==ipin and diagnostic['failed']==failed.name
     and diagnostic['original_log']==sha(stop) and diagnostic['transcript']==sha(probe/'probe.log') and
     diagnostic['source_unchanged'] and diagnostic['uuid_change_in_child'] and diagnostic['fsck_before_after'],'diagnostic')
files.extend(probe/key for key in ['probe.log','verified.json','serial.json','console.log'])
extras=[read(p/'serial.json') for p in other.glob('slotr4liveprobe-amd64-*') if (p/'serial.json').is_file()]
full=sorted(intervals+extra+extras,key=lambda v:v['start'])
need(all(a['end']<b['start'] for a,b in zip(full,full[1:])),'overlapping attempts')
summary=dict(complete_queue=full,diagnostic=diagnostic,installer_reliability='open',candidate=cid,index=ipin,cms=cpin,execution=intervals,other_runs=other_runs,results=results,physical_arm64='pending')
rows=[]
for e in intervals:
    job=e['task']
    rows.append(f"| [{job}](../{job}/verified.json) | {e['start'][:19].replace('T',' ')} | {e['end'][11:19]} | {e['samples']} | 0 |")
table=chr(10).join(rows)
report=f"""# ZunoOS Managed Alpha 1.3.19 R4 · Clean installation

**Six functional checks passed in QEMU. The first x86-64 install failed and its cause remains open.** Each architecture used a fresh encrypted virtual disk on Seagate. The release index and media were read-only. HD2 holds the private evidence.

| Guest | Fresh install and recovery record | Desktop update | Operator rollback |
|---|---|---|---|
| ARM64 | 1.3.10 A · matched | 1.3.19 B · confirmed | 1.3.10 A · healthy |
| x86-64 | 1.3.10 A · matched | 1.3.19 B · confirmed | 1.3.10 A · healthy |

## What was verified

1. The R4 installer authenticated its template and provisioned a new encrypted disk. Each guest created a recovery record for its installed image and saved header. Its SHA-256 matched on readback. Each exported disk matched all 9,332,326,400 source bytes. Both rescue sessions per install completed all five read-only filesystem check passes.
2. From A, the graphical picker submitted the signed update once. The updater verified the expected manifest and payload. Slot B was marked good before the healthy signal, showed 1.3.19 after login and matched the signed root payload. A stayed intact.
3. A disposable child of confirmed B used a temporary serial console for the operator rollback. The test restored and checked the original boot configuration before using RAUC to select A. An ordinary boot reached A. Reviewing and cancelling the update started no installer. Both full root partition hashes matched their earlier values.
4. Native Files reopened maple.txt and willow.txt after cold boots on A, B and restored A. The check compared visible text and document lengths. The note hashes in the records identify the expected test strings.

5. Across 16 installed-system boots, the early root check verified the expected SHA-256 before the system reached the desktop or operator console. Neither guest reported the earlier fsck.squashfs warning.

## Signed package
Release index SHA-256 `{ipin}`

Detached CMS SHA-256 `{cpin}`

## Serialized test record

| Evidence | Start (IST) | End (IST) | Process samples | Observed overlaps |
|---|---|---|---|---|
{table}

Other attempts excluded from the pass count — {', '.join(sorted(other_runs)) or 'none'}.

## Installation attempts

The [first x86-64 install](../slotr4liveclean-amd64-1/amd64/install.log) authenticated its input and verified the copy. The installer returned failure when tune2fs exited with status 1 during boot UUID assignment. No recovery binding was created. The original tool stderr was unavailable. A fresh disk with unchanged signed media completed the sequence. A [separate diagnostic]({(probe/'verified.json').as_uri()}) used a new copy-on-write child of the failed workspace, checked the boot filesystem before and after changing the UUID and confirmed that the original workspace hash was unchanged. This does not establish why the original run failed. Keep x86-64 installer reliability open.

The first ARM64 attempt stopped before QEMU started. The test harness compared the verifier template with the architecture-specific verifier. The corrected check validates the template and rendered file separately against their build records. The audit also regenerates both verifier hashes. No signed image was changed.

[Detailed results and SHA-256 hashes](verification.json) · [Evidence checksums](SHA256SUMS)

## Scope

One signed clean-install sequence per guest passed. The earlier intermittent R1 binding failure remains recorded. This exercise covered recovery record creation and operator rollback. Recovery-key restoration and automatic fallback from a failed B boot are separate checks. Physical ARM64 remains pending. No deployment or publication.
"""
write(dest/'verification.json',summary)
write(dest/'Verified-results.md',report)
files.extend([dest/'verification.json',dest/'Verified-results.md',sigpath,index_path])
sums={os.path.relpath(path,dest):sha(path) for path in files}
write(dest/'SHA256SUMS',''.join(f'{h}  {n}\n' for n,h in sorted(sums.items())))
lines=(dest/'SHA256SUMS').read_text().splitlines()
need(len(lines)==len(files) and all(sha(dest/line[66:])==line[:64] for line in lines),'report readback')
write(out/'verified.json',dict(path=str(dest),index=ipin,cms=cpin,jobs=[i['task'] for i in intervals],
    report=sha(dest/'Verified-results.md'),candidate=cid,physical_arm64='pending',release=False,checksums=sha(dest/'SHA256SUMS'),checked=len(files)))
print('PASS',len(files),'evidence checksums and six stage records',dest)
