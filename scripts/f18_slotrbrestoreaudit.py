"""Audit isolated disk and offline file trials with the selected signed release."""
from datetime import datetime as _timestamp
import sys
live_r3=sys.argv[1].startswith('slotr3live')
if live_r3:
    from core06_r3_index import *
    revision,prefix,release_id='R3','slotr3live',cid
    sig,cp=authenticate_r3()
    ip=ipin
    doc=json.loads(blob,object_pairs_hook=verify['parse_object'])
    review=good('slotr3liveretryaudit','both')
    prior_review=read(review/'verified.json')
    need(sha(review/'audit.json')==prior_review['audit']=='e4af28a494264db77a75c8a05a647611d16a20411ef2261f150ea9f89e10d045' and
         ip==prior_review['index'] and cp==prior_review['cms'] and doc['candidate']==cid,'R3 signed reference')
    history=read(review/'audit.json')['results']
    files=[sigpath,index_path,review/'audit.json',review/'verified.json']
else:
    from core06_r2 import *
    revision,prefix,release_id='R2','slotrb',rid
    e=other/'Rescue-1.3.19-R2'
    files=[e/'release-index.cms',e/'Index-Offline-Signing/release-index.json']
    blob=(r2/'release-index.json').read_bytes()
    sig=files[0].read_bytes()
    verify['check_index_bytes'](openssl,blob,sig,trust,enrollment)
    ip,cp=digest(blob),digest(sig)
    doc=json.loads(blob)
    need(ip==result('freeze','both')['index']==sha(files[1]) and doc['candidate']==rid,'frozen index')
need(arch=='both','summary')
checks={row['path']:row['sha256'] for row in doc['artifacts']}
intervals=[]
records={}
def log(path):
    return path.read_text(errors='replace').replace('\r','')
def previews(folder,slot,version):
    t=trace(folder/'boot.log',['GRUB_SELECT slot='+slot,'M12_ENCRYPTED_STATE_UNLOCKED','HEALTHY slot='+slot+' version='+version,
           'LOGIN_ACTIVE','DOCUMENT_OPEN bytes=24','DOCUMENT_OPEN bytes=22','reboot: Power down'])
    need(version+' | slot '+slot in log(folder/'system.txt') and t.count('GRUB_SELECT slot=')==1,'desktop identity')
    for filename,content in (('maple.txt','Silver clouds over water'),('willow.txt','Amber leaves in autumn')):
        need(digest(content.encode())==prior['notes'][filename] and content in ' '.join(log(folder/filename).split()),'preview')
for cpu in arches:
    auth=read(good('slotr3cms',cpu)/'verified.json') if live_r3 else result('cms',cpu)
    need(auth['cms']==cp and auth['release_index']==ip and auth['accepted'] and auth['altered_refused'],'CMS')
    retry,disk,restore=[good(prefix+step,cpu) for step in ('retry','disk','files')]
    prior,d,r=[read(job/'verified.json') for job in (retry,disk,restore)]
    for job,rec in ((disk,d),(restore,r)):
        meta=read(job/'serial.json')
        need(meta['task']==job.name and meta['samples'] and meta['status']==0 and not meta['collisions'],'isolated')
        intervals.append(meta)
        need(rec['cms']==cp and rec['index']==ip and rec['rescue']==checks[media(cpu)] and rec['arch']==cpu
             and rec['parent']==retry.name and rec['binding']==prior['binding'] and rec['notes']==prior['notes']
             and rec['physical_arm64']=='pending','identity')
        if live_r3:
            need(rec['candidate']==cid and rec['credentials_checked'] and not rec['release']
                 and rec['reviewed_retry']==prior_review['audit'] and rec['signature']==history[cpu]['signature']
                 and prior['roots']==history[cpu]['roots'] and rec['notes']==history[cpu]['notes']
                 and rec['source_stamp']==history[cpu]['disk'] and rec['source_chain']==history[cpu]['chain']
                 and rec['source_stamps']==[stable(Path(f)) for f in history[cpu]['chain']],'retry provenance')
            for k,h in rec['transcripts'].items():need(sha(job/k)==h,'transcript digest')
            child=scratch/job.name/cpu/('ordinary.qcow2' if job==disk else 'restored-files.qcow2')
            need(stable(child)==rec['disk'],'test disk identity')
        for path in job.rglob('*'):
            if not path.is_file():continue
            need(path.resolve()==path and path.stat().st_size<32*2**20,'small evidence files')
            files.append(path)
            if path.suffix=='.log':
                t=trace(path,[])
                need(not re.search(r'SQUASHFS error|oom-kill|worker query timed out|reboot: Restarting system|STEP_RC=[1-9]',t),'unexpected condition '+str(path))
    denied=disk/cpu/'refused-1'
    failure=trace(denied/'boot.log',['GRUB_SELECT slot=B','M12_UNLOCK_FAILED_NO_DESKTOP','reboot: Power down'])
    need(failure.count('No key available with this passphrase')==d['refused']==3 and
         not re.search('M12_ENCRYPTED_STATE_UNLOCKED|GREETER_FRAME|LOGIN_ACTIVE|HEALTHY slot=',failure),'refusal')
    state=read(denied/'encrypted-partition.json')
    need(state==d['state'] and state['bytes']==6979321856 and state['allocated_overlay_bytes_in_partition']==0
         and state['before_sha256']==state['after_sha256'],'unchanged encrypted state')
    t=trace(denied/'compare.log',['ZUNO_RESCUE_FS VERIFIED device=/dev/vda3 passes=5',
            'PARTITION_before '+state['before_sha256'],'PARTITION_after '+state['after_sha256'],'reboot: Power down'])
    strict_fsck(t,'C2ROOT')
    need(d['unlocks']==['recovery','disk'] and d['account_refused'] and d['root_B']==prior['roots']['B'],'B restored')
    trace(disk/cpu/'recovery/boot.log',['GREETER_FRAME','AUTH_DENIED','LOGIN_ACTIVE'])
    for name in ('recovery','ordinary'):previews(disk/cpu/name,'B','1.3.19')
    need(r['collision_refused'] and r['uid']==996 and r['mode']=='0600' and r['root_A']==prior['roots']['A'],'destination integrity')
    for phase in ('export','restore'):
        path=restore/cpu/(phase+'.log')
        need(sha(path)==r['logs'][phase],'rescue log hash')
        t=trace(path,['ZUNO_RESCUE_FS VERIFIED device=/dev/vda3 passes=5','STATE_OPEN','reboot: Power down'])
        strict_fsck(t,'C2ROOT')
        for filename,h in prior['notes'].items():
            need(t.count(h+'  '+filename)==2 and t.count(filename+': OK')==2,'readbacks')
        if phase=='restore':need(t.index('File exists')<t.rindex('maple.txt: OK'),'no overwrite')
    previews(restore/cpu/'restored-files','A','1.3.10')
    if live_r3:
        transfer=scratch/restore.name/cpu/'private-transfer.img'
        before=stable(transfer)
        need(transfer.stat().st_size==32*2**20 and sha(transfer)==r['transfer'] and stable(transfer)==before,'transfer readback')
        need(r['destination']=='1.3.10 A' and r['source']=='1.3.19 B','version scope')
        files.append(retry/'verified.json')
    records[cpu]=dict(disk=d,files=r)
if live_r3:
    need(frozen_r3()==(frozen,pins) and sigpath.read_bytes()==sig,'signed media unchanged')
    need(read(review/'serial.json')['end']<min(i['start'] for i in intervals),'separate from retry')
    need(records['arm64']['disk']['state']['before_sha256']!=records['amd64']['disk']['state']['before_sha256'],'independent disks')
intervals.sort(key=lambda v:v['start'])
need(all(_timestamp.fromisoformat(a['end'])<_timestamp.fromisoformat(b['start']) for a,b in zip(intervals,intervals[1:])),'serialized')
tasks=[v['task'] for v in intervals]
excluded=sorted(x.name for x in other.iterdir() if re.fullmatch(prefix+r'(disk|files)-(arm64|amd64)-[0-9]+',x.name) and x.name not in tasks)
rows=chr(10).join(f"| [{v['task']}](../{v['task']}/verified.json) | {v['start'][:19].replace('T',' ')} | {v['end'][11:19]} | {v['samples']} | 0 |" for v in intervals)
review_note=''
if live_r3:
    first=other/'slotr3liverestoreaudit-both-1'
    if first!=out and (first/'serial.json').exists() and read(first/'serial.json')['status']!=0:
        need("module 'datetime' has no attribute 'fromisoformat'" in log(first/'console.log'),'review failure reason')
        files.extend([first/'serial.json',first/'console.log'])
        review_note=('The [first report attempt](../slotr3liverestoreaudit-both-1/console.log) stopped during timestamp parsing. '
                     'After fixing the import conflict, the review rechecked the original four guest records and their execution intervals. '
                     'The failed reporting attempt is excluded from the guest count.')
report=f"""# ZunoOS 1.3.19 {revision} · Encrypted disk and offline Personal file recovery

**CORE-06 · 4/4 QEMU checks passed.** Each architecture used its own confirmed 1.3.19 B disk from the signed retry. The rescue images matched the signed {revision} release index. Disposable virtual disks stayed on Seagate.

| Check | x86-64 | ARM64 |
|---|---|---|
| Incorrect disk passphrase | 3 refusals, powered off | 3 refusals, powered off |
| Encrypted state after refusal | SHA-256 unchanged | SHA-256 unchanged |
| Recovery unlock and subsequent normal unlock | Both passed | Both passed |
| Offline recovery and cold reopen | Both files | Both files |

## What the tests established

After the third refusal, neither guest reached the login screen. Signed rescue read 6,979,321,856 bytes per encrypted partition before and after refusal. The hashes matched and the refusal disk allocated no new blocks in that partition.

The recovery key unlocked the disk. The desktop separately rejected an incorrect account password before accepting the correct one. A further cold boot accepted the normal disk passphrase. Native Files showed both expected texts on both boots. The full B root hash matched the signed installation reference.

In a separate test, the rescue shell unlocked the stopped 1.3.19 B source with its recovery key and mounted it read-only. Only two synthetic notes passed through a private, unencrypted 32 MiB transfer image. A separate rescue boot restored them into an encrypted child of the original 1.3.10 A install, before any notes had been created. The original disks remained read-only. An attempted duplicate link failed and the existing file remained intact.

SHA-256 checks covered each source, transfer on both boots and restored file. Owner UID 996 and permissions 0600 matched. After a cold boot on A, Files displayed both restored texts. The A root partition matched the original.

| Personal file | SHA-256 |
|---|---|
| maple.txt | {prior['notes']['maple.txt']} |
| willow.txt | {prior['notes']['willow.txt']} |

## Verification records

Release index SHA-256 `{ip}`

Detached CMS SHA-256 `{cp}`

| Encrypted state | SHA-256 before and after the refusals |
|---|---|
| ARM64 | {records['arm64']['disk']['state']['before_sha256']} |
| x86-64 | {records['amd64']['disk']['state']['before_sha256']} |

## Serialized runs

| HD2 evidence | Start (IST) | End (IST) | Process samples | Observed overlaps |
|---|---|---|---|---|
{rows}

Excluded guest runs — {', '.join(excluded) or 'none'}.

{review_note}

[Detailed results](verification.json) · [Evidence checksums](SHA256SUMS)

Scope covers intact encrypted storage and a command-line rescue workflow with test credentials. Damaged-header repair, a graphical recovery wizard and physical ARM64 are outside these results. No publication or deployment.
"""
write(out/'Verified-results.md',report)
write(out/'verification.json',dict(index=ip,cms=cp,candidate=release_id,results=records,execution=intervals,excluded=excluded,physical_arm64='pending'))
files.extend([out/'verification.json',out/'Verified-results.md'])
sums={os.path.relpath(p,out):sha(p) for p in files}
write(out/'SHA256SUMS',''.join(f'{h}  {n}\n' for n,h in sorted(sums.items())))
lines=(out/'SHA256SUMS').read_text().splitlines()
need(len(lines)==len(files) and all(sha(out/line[66:])==line[:64] for line in lines),'evidence readback')
write(out/'verified.json',dict(index=ip,cms=cp,candidate=release_id,release=False,report=sha(out/'Verified-results.md'),tasks=tasks,checked=len(files),checksums=sha(out/'SHA256SUMS'),physical_arm64='pending'))
print('PASS',len(files),'checksums and four signed recovery runs')
