"""Check the memory receipts against raw traces and parent hashes in the isolated queue."""
from core06_r2 import *
from datetime import datetime
need(arch=='both','joint review')
anchor=read(good('slotrbaccept','both')/'verified.json')
ip,cp=anchor['index'],anchor['cms']
index=(r2/'release-index.json').read_bytes()
sig=(other/'Rescue-1.3.19-R2/release-index.cms').read_bytes()
need(digest(index)==ip and digest(sig)==cp,'signed reference')
verify['check_index_bytes'](openssl,index,sig,trust,enrollment)
assets={item['path']:item['sha256'] for item in json.loads(index)['artifacts']}
incident=other/'slotrbcut-arm64-1/arm64/cut/control.log'
prior=good('slotrbaccept','both')
need(sha(prior/'audit.json')==anchor['audit'] and sha(incident)==read(prior/'audit.json')['incident']['trace'],'original failure')
timeline=[]
proof={}
def retain(p):
    need(p.is_file() and not p.is_symlink() and p.stat().st_size<64*2**20,'bounded proof')
    proof[os.path.relpath(p,out)]=sha(p)
retain(incident)
retain(prior/'audit.json')
retain(prior/'verified.json')
for path in sorted(other.glob('slotmem*-*/serial.json')):
    meta=read(path)
    need(meta['task']==path.parent.name and meta['samples']>0,'record')
    timeline.append(meta)
    for item in path.parent.rglob('*'):
        if item.is_file():retain(item)
timeline.sort(key=lambda row:row['start'])
for i,j in zip(timeline,timeline[1:]):
    need(datetime.fromisoformat(i['end'])<=datetime.fromisoformat(j['start']),'overlap')
def receipt(kind,cpu):
    p=good(kind,cpu)
    v=read(p/'verified.json')
    need(v['arch']==cpu and v['cms']==cp and v['index']==ip and v['physical_arm64']=='pending','scope')
    return p,v
build,compiler=receipt('slotmembuild','both')
need(sha(build/('build-'+build.name+'.log'))==compiler['log'] and compiler['installer']==sha(scripts/'install-slot-updater.sh'),'compiler evidence')
need(all(sha(scripts.parent/'updates-c1-r1'/n)==h for n,h in compiler['sources'].items()),'source')
def metrics(path,rec,manifest):
    need(sha(path)==rec['trace'] and rec['monitor']==sha(scripts/'slotmem-monitor.sh'),'monitor evidence')
    t=path.read_text(errors='replace').replace('\r','')
    need('STAGE_RESULT 0' in t and 'STAGE_COMPLETE inactive_ready=1' in t and 'ZUNO_TRUST VERIFIED manifest_sha256='+manifest+' payload_verity=1' in t,'completion')
    data=[list(map(int,l.split()[1:])) for l in t.splitlines() if re.fullmatch(r'MEM( \d+){10}',l)]
    limit=list(re.search(r'LIMITS (\S+) (\S+)',t).groups())
    need(len(data)==rec['samples'] and rec['peak_sample']==max(data,key=lambda row:row[1]) and limit==rec['limits'],'sample crosscheck')
    times=[float(re.search(r'\[\s*([0-9.]+)\] zuno-update\[\d+\]: ZUNO_M9 '+marker,t)[1])
           for marker in ('INSTALL_WORKER_BEGIN','COPY_COMPLETE','INSTALL_WORKER_COMPLETE')]
    need(len(data)>2 and times[0]<times[1]<times[2],'measurement order')
    maximum=list(map(max,zip(*data)))
    need(maximum[0]==int(re.search(r'COPY_COMPLETE bytes=(\d+)',t)[1]) and not maximum[-1]
         and not re.search('Killed process|oom-kill|Kernel panic|SQUASHFS error|worker query timed out',t),'copy')
    copying=[row for row in data if 0<row[0]<maximum[0]]
    need(copying,'copy window')
    return dict(copy_peak_sample=max(row[1] for row in copying),samples=len(data),peak_bytes=maximum[1],max_file=maximum[3],max_dirty=maximum[4],
                high_events=maximum[7],max_events=maximum[8],kills=maximum[9],limits=limit,
                copy_s=round(times[1]-times[0],3),worker_s=round(times[2]-times[0],3))
table=[]
runs={}
for cpu in ('arm64','amd64'):
    oldp,old=receipt('slotmemprobe',cpu)
    fixp,fix=receipt('slotmemfix',cpu)
    src=result('picker',cpu)
    need(fix['variant'] and not fix['release'] and fix['tool']==compiler['tools'][cpu] and
         old['updater']==fix['old']!=fix['tool']['hash']==fix['monitor']['updater'] and
         fix['binding']==old['binding']==src['binding'] and fix['bundle']==old['bundle']==assets[update(cpu)] and
         fix['B']==src['confirmed_B'] and fix['notes']==old['notes']==src['notes'],'anchor and slot B')
    full=metrics(oldp/cpu/'baseline/control.log',old,src['manifest'])
    patch=metrics(fixp/cpu/'baseline/control.log',fix['monitor'],src['manifest'])
    need(full['limits']==['max','67108864'] and patch['limits']==['33554432','67108864']
         and full['max_events']>0 and patch['max_events']==0 and patch['peak_bytes']<full['peak_bytes'],'memory result')
    cut=fix['cut']
    need(cut['cut_log']==sha(fixp/cpu/'cut/control.log') and cut['after']==[cut['target'][0],cut['before'][1]]
         and cut['after'][0]!=cut['before'][0] and cut['after'][1]!=cut['target'][1]
         and cut['recovered_A']['partition_sha256']==fix['A']['partition_sha256'],'interrupted slot')
    for label,markers in [('recovered',['GRUB_SELECT slot=A','HEALTHY slot=A version=1.3.10','LOGIN_ACTIVE']),
                   ('retry',['ZUNO_UPDATE_UI SUBMITTED','ZUNO_TRUST VERIFIED manifest_sha256='+src['manifest']+' payload_verity=1','ZUNO_UPDATE_UI READY']),
                   ('retry-B',['GRUB_SELECT slot=B','CONFIRM_MARKED slot=B','HEALTHY slot=B version=1.3.19','LOGIN_ACTIVE']),
                   ('notes-B',['GRUB_SELECT slot=B','HEALTHY slot=B version=1.3.19','LOGIN_ACTIVE'])]:
        path=fixp/cpu/label
        trace(path/'boot.log',markers+['reboot: Power down'])
        if label in ('recovered','notes-B'):
            for fn,note in [('maple.txt','Silver clouds over water'),('willow.txt','Amber leaves in autumn')]:
                need(digest(note.encode())==fix['notes'][fn] and note in ' '.join((path/fn).read_text().split()),'saved note')
    root=scratch/fixp.name/'artifacts/trial.squashfs'
    need(root.resolve()==root and not root.stat().st_mode&0o222 and sha(root)==fix['A']['prefix_sha256']
         and fix['assembly']==sha(fixp/'assembly.log'),'engineering image')
    runs[cpu]=dict(original=full,variant=patch,variant_root=str(root),receipt=fix,baseline=oldp.name,test=fixp.name)
    for label,entry,where in [('Stock',full,oldp),('Rebuilt',patch,fixp)]:
        table.append(f"| {'ARM64' if cpu=='arm64' else 'x86-64'} | [{label}](../{where.name}/verified.json) | {entry['copy_peak_sample']/2**20:.2f} | {entry['peak_bytes']/2**20:.2f} | {entry['max_file']/2**20:.2f} | {entry['max_events']:,} | {entry['copy_s']:.2f} | {entry['worker_s']:.2f} |")
    print('Verified',cpu,full,patch)
tests=subprocess.run([sys.executable,'-B','-m','unittest','-v','test_slot_updater','test_release_readiness','test_f17_check_log'],
                     cwd=scripts,capture_output=True,text=True)
write(out/'host-tests.log',tests.stdout+tests.stderr)
need(tests.returncode==0 and tests.stderr.strip().endswith('OK') and 'Ran 28 tests' in tests.stderr,'host regressions')
files=['test_slot_updater.py','f18_slotmemprobe.py','f18_slotmemfix.py','f18_slotmembuild.py','f18_slotmemreview.py','core06_lab.py',
       'f18_slotcut.py','slotmem-root.sh','slotmem-monitor.sh','compile-slotmem.sh','install-slot-updater.sh',
       'build-storage-profiles.py','build-desktop-update-trial.sh','f18_queue.py','f18_vm.py','roadmap_progress.py']
write(out/'tools.json',{n:sha(scripts/n) for n in files})
write(out/'evidence.sha256',''.join(f'{h}  {n}\n' for n,h in sorted(proof.items())))
write(out/'review.json',dict(index=ip,cms=cp,tests=runs,queue=timeline,compiler=compiler,original_failure=sha(incident)))
failures=[j['task'] for j in timeline if j['status'] or j['collisions']]
need(all(not j['collisions'] for j in timeline if not j['status']),'queue collision')
report=f"""# CORE-06 · Starting updater memory

{datetime.now().astimezone().isoformat(timespec='seconds')} · ZunoOS Managed Alpha 1.3.19 R2 · Private engineering checks

**The engineering fix passed on both QEMU targets. Signed R2 remains affected.** The installer supplies 1.3.10 on A. Its updater must finish staging the signed 1.3.19 bundle before B can run. Replacing only B would leave the vulnerable first update unchanged. Physical ARM64 remains pending. No release or deployment.

## Diagnosis

The [original ARM64 failure](../slotrbcut-arm64-1/arm64/cut/control.log) killed the update worker in its memory group before verification. Both system roots subsequently matched the control. User data on that specific failed overlay was not qualified. The [previous review](../{prior.name}/Verified-results.md) remains unchanged.

In the instrumented baselines both guests completed the update. The kill did not recur. Both executable hashes matched the old C1 binaries. The desktop picker build had refreshed the shell and controls while inheriting the earlier slot A worker. Its memory.high was unlimited and memory.max was 64 MiB. Cached file pages dominated the worker's charge, with repeated hard-limit events during the large copy. This supports staging cache pressure as the likely mechanism. The original kill had no contemporaneous page breakdown.

## Change

The starting-image build now compiles the existing bounded Rust worker, installs it with the desktop controls and checks the packed binary. It flushes in 2 MiB intervals, requests cache eviction on synchronized ranges and uses a 32 MiB soft threshold. The 64 MiB hard ceiling remains. No new resident service or runtime dependency was added. [Offline compiler results](../{build.name}/verified.json) cover 14 tests per target. The ARM64 executable changed from 383,256 to {compiler['tools']['arm64']['bytes']:,} bytes and x86-64 from 436,664 to {compiler['tools']['amd64']['bytes']:,} bytes.

A separate build used that installer helper on fresh children of the signed R2 clean installations. Only the executable was replaced in each A filesystem. The build compared content, modes, owner and type, checked the packaged executable, then read back the partition. These A roots are unsigned engineering artifacts. The signed update, recovery binding records and original disks were preserved.

## Observations

| Guest | Evidence | Copy peak MiB | Whole worker peak MiB | Max file cache MiB | Hard-limit events | Copy seconds | Worker seconds |
|---|---|---:|---:|---:|---:|---:|---:|
{chr(10).join(table)}

One monitored full update per variant and architecture, with two virtual CPUs, 3 GiB guest RAM, a shared read-only input and the same signed bundle per pair. The monitor sampled roughly every 0.2 seconds. Values are sampled group charges, including cache. Copy peak uses the samples where the staging file was nonempty and still below final size. Whole worker peak includes verification and installation. The maximum file sample can occur at a different time from the maximum total. Hard-limit events are the largest observed memory.events max counter, not kill counts. Durations are guest log intervals, not hardware benchmarks. The sample size cannot establish long-term reliability.

## Recovery regression

On a separate child per architecture the worker verified the real signed manifest. At the 50% copy event the test paused RAUC and synced the guest. Early B blocks matched the new target, a late block still matched the old slot and A remained first in the boot order. QEMU stopped and a new child booted 1.3.10 A. The full A hash matched the rebuilt root. Files reopened maple.txt and willow.txt. One desktop picker submission retried the signed update, confirmed 1.3.19 B, logged in and reopened both files after a further cold boot. The complete B hash matched the earlier signed reference. This test covers a controlled interruption, not a physical power failure.

## Evidence and release decision

[Host checks](host-tests.log) · [Detailed results](review.json) · [Evidence hashes](evidence.sha256) · [Queue receipt](serial.json)

Index SHA-256 · {ip}

CMS SHA-256 · {cp}

All 28 host checks passed, including rejection of missing or linked worker inputs. The queue recorded {len(timeline)} preceding investigation jobs. Excluded attempts · {', '.join(failures) or 'none'}. The first compiler run printed passing results with terminal formatting that the parser missed. Its record was retained, the parser corrected and both builds repeated. The first ARM64 variant completed staging but the host compared a tuple with a list and stopped the workflow. The check now normalizes the two limits and the whole run was repeated on a new disk. Builder initramfs messages about a skipped filesystem check are not a filesystem pass. The guest instrumentation used the strict rescue check. The older missing SquashFS helper warning remains separate.

**Keep CORE-06 open.** To deliver the fix, rebuild the installer templates from the qualified A roots, bind the new hashes, obtain offline rescue and index signatures and repeat clean installation, trust refusal, interruption, recovery and retry on the signed successor. Existing R2 installations on A need a separately authenticated remediation path. Continue independent review and the other Beta gates.
"""
write(out/'Verified-results.md',report)
write(out/'verified.json',dict(arch='both',index=ip,cms=cp,physical_arm64='pending',release=False,
    report=sha(out/'Verified-results.md'),details=sha(out/'review.json'),evidence=sha(out/'evidence.sha256'),
    variants={cpu:data['test'] for cpu,data in runs.items()}))
outputs=[p for p in sorted(out.iterdir()) if p.is_file() and p.name!='console.log']
write(out/'SHA256SUMS',''.join(f'{sha(p)}  {p.name}\n' for p in outputs))
for line in (out/'SHA256SUMS').read_text().splitlines():
    h,n=line.split('  ',1)
    need(sha(out/n)==h,'output readback')
print('Reviewed engineering workers and retained failed runs. Signed R2 untouched.')
