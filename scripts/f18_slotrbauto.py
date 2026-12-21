"""Review signed R2 automatic fallback and retries inside the serial queue."""
from core06_r2 import *
from datetime import datetime
need(arch=='both','summary only')
idx=(r2/'release-index.json').read_bytes()
sig=(other/'Rescue-1.3.19-R2/release-index.cms').read_bytes()
verify['check_index_bytes'](openssl,idx,sig,trust,enrollment)
ip,cp=digest(idx),digest(sig)
doc=json.loads(idx)
need(ip==result('freeze','both')['index'] and doc['candidate']==rid,'signed R2')
checks={a['path']:a['sha256'] for a in doc['artifacts']}
inventory=r2/'inventory/source-inventory.json'
need(sha(inventory)==checks['inventory/source-inventory.json'],'signed inventory')
trial=runpy.run_path(str(scripts/'test-picker-1312-auto-rollback.py'))
intervals=[]
records={}
files=[other/'Rescue-1.3.19-R2/release-index.cms',other/'Rescue-1.3.19-R2/Index-Offline-Signing/release-index.json']
need(sha(files[-1])==ip,'reviewed signing copy')
for cpu in arches:
    auth=result('cms',cpu)
    need(auth['cms']==cp and auth['release_index']==ip and auth['accepted'] and auth['altered_refused'],'CMS evidence')
    spec=read(inventory)['architectures'][cpu]
    picker,back,retry=[good('slotrb'+k,cpu) for k in ('picker','back','retry')]
    p,f,r=[read(d/'verified.json') for d in (picker,back,retry)]
    need(f['parent']==picker.name and r['parent']==back.name and f['staged_stamp']==p['staged'],'preboot source')
    need(f['binding']==r['binding']==p['binding'] and p['notes']==f['notes']==r['notes'],'saved data lineage')
    need(f['original']==f['recovered']==r['roots']==dict(A=p['initial_A'],B=p['confirmed_B']) and
         r['roots']['B']['prefix_sha256']==spec['root_sha256'],'full partition digests')
    need(r['chain'][-len(f['chain']):]==f['chain'],'retry on recovered image')
    trial['audit_boot_logs'](back/cpu,trial_version='1.3.19')
    for job,value in ((back,f),(retry,r)):
        meta=read(job/'serial.json')
        need(meta['task']==job.name and meta['samples']>0 and meta['status']==0 and not meta['collisions'],'isolation')
        intervals.append(meta)
        need(value['arch']==cpu and value['index']==ip and value['cms']==cp and value['physical_arm64']=='pending','signed source')
        need(value['bundle']==checks[update(cpu)] and value['rescue']==checks[media(cpu)] and
             value['manifest']==spec['update']['manifest_sha256'],'arch media')
        for path in job.rglob('*'):
            if not path.is_file():continue
            need(path.resolve()==path and path.stat().st_size<32*2**20,'small local records')
            files.append(path)
            if path.suffix!='.log':continue
            text=path.read_text(errors='replace')
            need(not re.search(r'Kernel panic|Oops:|I/O error|File system check failed|fsck exited|EXT4-fs error|SQUASHFS error|oom-kill|worker query timed out|ZUNO_RESCUE_FS REFUSED',text),'fault '+str(path))
            expected=int(path==back/cpu/'fallback/boot.log')
            need(text.count('HEALTH_FAILED')==expected and text.count('reboot: Restarting system')==expected,'unexpected failure or restart')
    for path in (back/cpu/'files-A',retry/cpu/'ordinary-1',retry/cpu/'ordinary-2'):
        for name,note in [('maple.txt','Silver clouds over water'),('willow.txt','Amber leaves in autumn')]:
            need(note in ' '.join((path/name).read_text().split()) and digest(note.encode())==p['notes'][name],'visible preview')
    clear=(retry/cpu/'clear-fault.log').read_text()
    need('GRUB_CONFIG_RESTORED_RECOVERED_ENV_PRESERVED' in clear,'fault removed without resetting counters')
    install=(retry/cpu/'retry/boot.log').read_text()
    need(install.count('ZUNO_UPDATE_UI SUBMITTED')==install.count('INSTALL_WORKER_BEGIN')==1 and
         'ZUNO_TRUST VERIFIED manifest_sha256='+r['manifest']+' payload_verity=1' in install and
         'INSTALL_WORKER_COMPLETE verified_exit=0' in install and 'ZUNO_UPDATE_UI READY' in install,'one verified submission')
    for stage in ('retry-B','ordinary-1','ordinary-2'):
        log=(retry/cpu/stage/'boot.log').read_text()
        need(re.findall(r'GRUB_SELECT slot=([AB])',log)==['B'] and 'HEALTHY slot=B version=1.3.19' in log and
             'LOGIN_ACTIVE' in log and 'INSTALL_WORKER_BEGIN' not in log and 'reboot: Power down' in log,'healthy B')
        if stage=='retry-B':need(log.index('CONFIRM_MARKED slot=B')<log.index('HEALTHY slot=B'),'confirmation')
    records[cpu]=dict(rollback=f,retry=r)
intervals.sort(key=lambda entry:entry['start'])
need(all(datetime.fromisoformat(a['end'])<datetime.fromisoformat(b['start']) for a,b in zip(intervals,intervals[1:])),'no overlap')
tasks=[e['task'] for e in intervals]
excluded=[x.name for x in other.iterdir() if re.fullmatch(r'slotrb(back|retry)-(arm64|amd64)-[0-9]+',x.name) and x.name not in tasks]
rows=chr(10).join(f"| [{e['task']}](../{e['task']}/verified.json) | {e['start'][:19].replace('T',' ')} | {e['end'][11:19]} | {e['samples']} | 0 |" for e in intervals)
report=f"""# ZunoOS 1.3.19 R2 · Automatic rollback and desktop retry

**CORE-06 · 4/4 checks passed in QEMU.** Each guest started from its own clean R2 install at the point after the signed update was staged and before B first booted.

| Target | Failed B trial | Automatic recovery | Desktop retry | Two further cold boots |
|---|---|---|---|---|
| x86-64 | 1.3.19 left unconfirmed | 1.3.10 A | 1.3.19 B confirmed | Both passed |
| ARM64 | 1.3.19 left unconfirmed | 1.3.10 A | 1.3.19 B confirmed | Both passed |

## Evidence

1. The test disabled the desktop session exclusively on B in a disposable child image on Seagate. It preserved the boot order and attempt counters. Each guest recorded one failed B health check, one restart, then a confirmed A boot with graphical login. The harness supplied normal disk unlocks. No operator selected A.
2. A stayed healthy on a cold boot. The picker allowed a review and cancellation and refused a malformed update during both recovered desktop sessions. The refusal logs reported that the inactive slot was untouched.
3. On a child of recovered A the test removed only the injected fault, comparing the restored configuration with the original and preserving the recovered boot environment. One picker submission verified the signed manifest and payload and installed the update. B confirmed before reporting healthy. Two more ordinary B boots reached the desktop.
4. Native Files showed the expected text of maple.txt and willow.txt on recovered A and on both additional B boots. These were screen and document length checks. Both full 1 GiB root partition hashes matched the initial references after recovery and after retry.

## Execution on the Mac

| Private evidence | Start (IST) | End (IST) | Process samples | Observed overlaps |
|---|---|---|---|---|
{rows}

Excluded attempts — {', '.join(sorted(excluded)) or 'none'}.

[Machine-readable records](verification.json) · [Evidence checksums](SHA256SUMS)

Scope was one simulated desktop-session failure and one retry per QEMU target. Physical ARM64 remains pending. No deployment or publication.
"""
write(out/'Verified-results.md',report)
write(out/'verification.json',dict(candidate=rid,index=ip,cms=cp,execution=intervals,other_attempts=excluded,results=records,physical_arm64='pending'))
files.extend([out/'Verified-results.md',out/'verification.json'])
sums={os.path.relpath(p,out):sha(p) for p in files}
write(out/'SHA256SUMS',''.join(f'{h}  {n}\n' for n,h in sorted(sums.items())))
lines=(out/'SHA256SUMS').read_text().splitlines()
need(len(lines)==len(files) and all(sha(out/line[66:])==line[:64] for line in lines),'readback')
write(out/'verified.json',dict(index=ip,cms=cp,tasks=tasks,checksums=sha(out/'SHA256SUMS'),checked=len(files),physical_arm64='pending'))
print('PASS',len(files),'checksums and four isolated runs')
