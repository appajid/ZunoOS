"""Audit signed R2 rehearsal records without reopening any large disk images."""
from core06_r2 import *
from datetime import datetime
need(arch=='both','summary')
dest=other/'Rescue-1.3.19-R2/Clean-install'
need(dest.resolve()==dest and not dest.exists(),'new report folder')
index=(r2/'release-index.json').read_bytes()
sig=(dest.parent/'release-index.cms').read_bytes()
verify['check_index_bytes'](openssl,index,sig,trust,enrollment)
ip,cp=digest(index),digest(sig)
doc=json.loads(index)
need(ip==result('freeze','both')['index'] and doc['candidate']==rid,'signed R2')
checks={a['path']:a['sha256'] for a in doc['artifacts']}
need(sha(r2/'inventory/source-inventory.json')==checks['inventory/source-inventory.json'],'inventory digest')
inventory=read(r2/'inventory/source-inventory.json')['architectures']
accepted=[]
intervals=[]
files=[]
results={}
for cpu in arches:
    auth=result('cms',cpu)
    need(auth['cms']==cp and auth['release_index']==ip and auth['accepted'] and auth['altered_refused'],'CMS evidence')
    stages=['slotrb'+x for x in ('clean','picker','revert')]
    group=[good(stage,cpu) for stage in stages]
    c,p,r=[read(job/'verified.json') for job in group]
    need(p['parent']==group[0].name and r['parent']==group[1].name,'paths')
    need(c['binding']==p['binding']==r['binding'] and c['fresh'] and c['fsck_passes']==[5,5] and c['export_bytes']==9332326400,'binding')
    for phase,h in c['logs'].items():
        need(sha(group[0]/cpu/(phase+'.log'))==h,'installer evidence digest')
    t=(group[0]/cpu/'install.log').read_text()
    need(t.count('BINDING_CREATED sha256=')==1 and c['binding']+'  installed.binding' in t and 'FULL_EXPORT_MATCH' in t,'binding readback')
    need(p['initial_A']==r['restored_A'] and p['confirmed_B']==r['retained_B'] and r['picker_review_cancel'],'rollback')
    need(p['manifest']==inventory[cpu]['update']['manifest_sha256'] and p['bundle']==checks[update(cpu)] and
         p['confirmed_B']['prefix_sha256']==inventory[cpu]['root_sha256'],'update')
    need(c['desktop']==r['desktop']=='1.3.10 A' and p['desktop']=='1.3.19 B','desktop versions')
    for job,record,view in zip(group,(c,p,r),('cold','read-files','files-A')):
        need(record['cms']==cp and record['index']==ip and record['arch']==cpu and record['rescue']==checks[media(cpu)],'R2 lineage')
        need(record['physical_arm64']=='pending','QEMU scope')
        for name,text in [('maple.txt','Silver clouds over water'),('willow.txt','Amber leaves in autumn')]:
            preview=' '.join((job/cpu/view/name).read_text().split())
            need(text in preview and digest(text.encode())==record['notes'][name],'visible note')
        for path in job.rglob('*'):
            if not path.is_file():continue
            need(path.resolve()==path and path.stat().st_size<32*2**20,'local evidence files only')
            files.append(path)
            if path.suffix=='.log':
                need(not re.search(r'Kernel panic|Oops:|I/O error|File system check failed|fsck exited|EXT4-fs error|SQUASHFS error|HEALTH_FAILED|oom-kill|worker query timed out|ZUNO_RESCUE.*REFUSED',path.read_text(errors='replace')),'fault '+str(path))
        meta=read(job/'serial.json')
        need(meta['task']==job.name and meta['samples']>0 and not meta['status'] and not meta['collisions'],'isolated stage')
        intervals.append(meta)
        accepted.append(job.name)
    results[cpu]=dict(clean=c,picker=p,rollback=r)
intervals.sort(key=lambda m:m['start'])
need(all(datetime.fromisoformat(a['end'])<datetime.fromisoformat(b['start']) for a,b in zip(intervals,intervals[1:])),'serialized sequence')
other_runs=[j.name for j in other.iterdir() if re.fullmatch(r'slotrb(clean|picker|revert)-(arm64|amd64)-[0-9]+',j.name) and j.name not in accepted]
need(results['amd64']['clean']['binding']!=results['arm64']['clean']['binding'],'distinct recovery records')
summary=dict(candidate=rid,index=ip,cms=cp,execution=intervals,other_runs=other_runs,results=results,physical_arm64='pending')
rows=[]
for e in intervals:
    job=e['task']
    rows.append(f"| [{job}](../../{job}/verified.json) | {e['start'][:19].replace('T',' ')} | {e['end'][11:19]} | {e['samples']} | 0 |")
table=chr(10).join(rows)
report=f"""# ZunoOS Managed Alpha 1.3.19 R2 · Clean installation

**Six checks passed in QEMU.** Each architecture used a fresh encrypted virtual disk on Seagate. The release index and media were read-only. HD2 holds the private evidence.

| Guest | Fresh install and recovery record | Desktop update | Operator rollback |
|---|---|---|---|
| ARM64 | 1.3.10 A · matched | 1.3.19 B · confirmed | 1.3.10 A · healthy |
| x86-64 | 1.3.10 A · matched | 1.3.19 B · confirmed | 1.3.10 A · healthy |

## What was verified

1. The R2 installer authenticated its template and provisioned a new encrypted disk. Each guest created a recovery record for its installed image and saved header. Its SHA-256 matched on readback. Each exported disk matched all 9,332,326,400 source bytes. Both rescue sessions per install completed all five read-only filesystem check passes.
2. From A, the graphical picker submitted the signed update once. The updater verified the expected manifest and payload. Slot B was marked good before the healthy signal, showed 1.3.19 after login and matched the signed root payload. A stayed intact.
3. A disposable child of confirmed B used a temporary serial console for the operator rollback. The test restored and checked the original boot configuration before using RAUC to select A. An ordinary boot reached A. Reviewing and cancelling the update started no installer. Both full root partition hashes matched their earlier values.
4. Native Files reopened maple.txt and willow.txt after cold boots on A, B and restored A. The check compared visible text and document lengths. The note hashes in the records identify the expected test strings.

## Serialized test record

| Evidence | Start (IST) | End (IST) | Process samples | Observed overlaps |
|---|---|---|---|---|
{table}

Other attempts excluded from the pass count — {', '.join(sorted(other_runs)) or 'none'}.

[Detailed results and SHA-256 hashes](verification.json) · [Evidence checksums](SHA256SUMS)

## Scope

One signed clean-install sequence per guest passed. The earlier intermittent R1 binding failure remains recorded. This exercise covered recovery record creation and operator rollback. Recovery-key restoration and automatic fallback from a failed B boot are separate checks. Physical ARM64 remains pending. No deployment or publication.
"""
dest.mkdir()
write(dest/'verification.json',summary)
write(dest/'Verified-results.md',report)
files.extend([dest/'verification.json',dest/'Verified-results.md',dest.parent/'release-index.cms',dest.parent/'Index-Offline-Signing/release-index.json'])
sums={os.path.relpath(path,dest):sha(path) for path in files}
write(dest/'SHA256SUMS',''.join(f'{h}  {n}\n' for n,h in sorted(sums.items())))
lines=(dest/'SHA256SUMS').read_text().splitlines()
need(len(lines)==len(files) and all(sha(dest/line[66:])==line[:64] for line in lines),'report readback')
write(out/'verified.json',dict(path=str(dest),index=ip,cms=cp,checksums=sha(dest/'SHA256SUMS'),checked=len(files)))
print('PASS',len(files),'evidence checksums and six stage records',dest)
