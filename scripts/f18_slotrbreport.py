"""Review the unsigned R2 package and the public-only signing request."""
from core06_r2 import *
from datetime import datetime
need(arch=='both','report')
inv,assets=parent_info()
stages=runpy.run_path(str(scripts/'roadmap_progress.py'))['rebuild']
folder=other/'Rescue-1.3.19-R2'
kitdir=folder/'Index-Offline-Signing'
packet=result('kit','both')
package=result('freeze','both')
need(packet['index']==package['index']==sha(kitdir/'release-index.json')==sha(r2/'release-index.json')!=r1index,'index')
need(sha(kitdir/'SHA256SUMS')==packet['kit_manifest'] and sha(r2/'SHA256SUMS')==package['checksums'],'checksums')
need(not (folder/'release-index.cms').exists() and not (r2/'release-index.cms').exists(),'pending owner signature')
subprocess.run(['shasum','-a','256','-c','SHA256SUMS'],cwd=kitdir,check=True)
need(set(read(good('slotrbkit','both')/'dry-run.json'))=={'wrong-digest','altered-index','no-custody'},'kit controls')
d=read(r2/'release-index.json')
need(d['candidate']==rid and d['version']=='1.3.19' and d['enrollment_sha256']==enrollment,'identity')
frozen_hash={r['path']:r['sha256'] for r in d['artifacts']}
items={}
times=[]
receipts={}
excluded=[]
def record(f):
    need(f.resolve()==f and f.is_file(),'regular evidence')
    items[f.relative_to(other).as_posix()]=sha(f)
for stage,label,both in stages[:-1]:
    receipts[stage]={}
    for cpu in (('both',) if both else arches):
        job=good('slotrb'+stage,cpu)
        proof=read(job/'serial.json')
        need(proof['task']==job.name and not proof['collisions'] and proof['status']==0 and proof['samples']>0,'isolated')
        times.append((proof['start'],proof['end'],job.name,proof['samples']))
        receipts[stage][cpu]=read(job/'verified.json')
        for f in job.rglob('*'):
            if f.is_file():record(f)
for f in other.glob('slotrb*/serial.json'):
    meta=read(f)
    if meta['status'] or meta['collisions']:
        excluded.append(dict(task=meta['task'],status=meta['status'],overlaps=len(meta['collisions'])))
        record(f);record(f.parent/'console.log')
times.sort()
gap=min((datetime.fromisoformat(v[0])-datetime.fromisoformat(u[1])).total_seconds() for u,v in zip(times,times[1:]))
need(gap>=0,'job overlap')
for f in kitdir.iterdir():record(f)
for cpu in arches:
    b,img=built(cpu)
    boot,test,guard,install,check=[receipts[k][cpu] for k in ('boot','test','guard','install','check')]
    need(b['prior']==assets[media(cpu)] and b['tool']==test['tool']==boot['tool']==tool(cpu)[1],'rebuilt tool')
    need(all(v['rescue']==b['sha256']==frozen_hash[media(cpu)] for v in (boot,test,guard,install)),'image linkage')
    need(check['index']==packet['index'] and check['ext4']==['C2ROOT','C2PAYLOAD'] and check['artifact_readback'],'readback')
    need(frozen_hash[update(cpu)]==assets[update(cpu)] and boot['template_pin']==inv[cpu]['rescue']['signed_pin_sha256'],'signed inheritance')
    need(test['bindings']==30 and test['sha256']==read(good('slotprobe',cpu)/'verified.json')['sha256'] and test['invalid_refused'] and test['overwrite_refused'],'binding')
    need(install['export_bytes']==9332326400 and len(install['notes'])==2 and len(guard['refused'])==5,'coverage')
    for step,name,h in [('make','assembly.log',b['log']),('boot','rescue.log',boot['log']),('test','binding.log',test['log']),('check',cpu+'.serial.log',check['serial_sha256'])]:
        need(sha(good('slotrb'+step,cpu)/name)==h,'log integrity')
    for mode,reason in guard['refused'].items():
        root=good('slotrbguard',cpu)
        case=read(root/(mode+'.json'))
        need(case['observed']==reason and case['parent']==b['sha256'] and case['trace']==sha(root/(mode+'.log')) and not case['console'] and case['poweroff'],'negative controls')
    for phase,h in install['logs'].items():
        need(sha(good('slotrbinstall',cpu)/cpu/(phase+'.log'))==h,'installation logs')
    for phase in ('seed','cold'):
        bootlog=good('slotrbinstall',cpu)/cpu/phase/'boot.log'
        trace(bootlog,['GRUB_SELECT slot=A','HEALTHY slot=A version=1.3.10','LOGIN_ACTIVE','reboot: Power down'])
src=out/'source'
src.mkdir()
for f in [*scripts.glob('f18_slotrb*.py'),*scripts.glob('core06*.py'),*scripts.glob('core06*.sh'),scripts/'f18_queue.py',scripts/'roadmap_progress.py',scripts.parent/'rescue/src/main.rs']:
    target=src/f.name
    shutil.copyfile(f,target)
    record(target)
write(out/'Evidence.sha256',''.join(f'{v}  {k}\n' for k,v in sorted(items.items())))
subprocess.run(['shasum','-a','256','--quiet','-c',out/'Evidence.sha256'],check=True,cwd=other)
lines=['# ZunoOS Managed Alpha 1.3.19 · Rescue revision 2','',
       '**Private QEMU candidate. Offline release-index signature pending.** Neither physical ARM64 nor Beta is approved. No publication or deployment.',
       '','## Results','',
       '| Test | x86-64 | ARM64 |','|---|---|---|',
       '| Embedded binding utility on the original workspace | 30/30 | 30/30 |',
       '| Invalid header and overwrite refused | 2/2 | 2/2 |',
       '| Disposable filesystem fault boots stopped before console | 5/5 | 5/5 |',
       '| Fresh encrypted provisioning and full export comparison | Pass | Pass |',
       '| Normal desktop login, save and cold reopen on 1.3.10 A | Pass | Pass |',
       '| Package hashes and read-only checks of both ext4 filesystems | Pass | Pass |',
       '','The original ARM64 image intermittently failed during recovery binding. The new utility maps the validated state extent read-only for UUID lookup. Only /usr/bin/zuno-rescue changed in the rescue file inventory. The original kernel, initramfs, signed template pins and 1.3.19 update bundles were preserved.',
       '','The 30 trials used fresh overlays of each original workspace. Every binding matched the prior successful digest. Each architecture also provisioned one new encrypted disk and compared all 9,332,326,400 exported bytes. Two ordinary boots saved and reopened maple.txt and willow.txt. Negative controls used separate overlays for damaged metadata, missing checker, incomplete output and exit codes 4 and 8.',
       '','The embedded template signatures authenticate the original templates. Signing the R2 index binds the replacement raw images. R1 update and rollback results are separate. Verify the returned CMS and changed-index refusal on both guests before signed R2 rehearsal.',
       '',f'Accepted jobs were serialized with a minimum observed gap of {gap:.0f} seconds. {sum(t[3] for t in times)} samples detected no overlap in these jobs. Sampling cannot detect all activity between observations. Verified {len(items)} evidence files.',
       '','## Offline signing','', 'SHA-256 values','~~~','SHA256SUMS  '+packet['kit_manifest'],'release-index.json  '+packet['index'],'~~~',
       '', 'Use the adjacent Index-Offline-Signing directory on HD2 while offline. Verify the independent hashes first. The public packet has no private keys. The refusal tests used an absent custody directory. Actual signing stays with the owner.',
       '','## Raw rescue images on Seagate','',str(r2),'','~~~']
for cpu in arches:
    lines.append(frozen_hash[media(cpu)]+'  '+media(cpu))
lines+=['~~~','','## Excluded attempts','']+[f"- {v['task']} · exit {v['status']} · {v['overlaps']} overlap samples" for v in excluded]
if not excluded:lines.append('None.')
write(out/'Verified-results.md','\n'.join(lines)+'\n')
write(out/'verified.json',dict(index=packet['index'],signature='pending',physical_arm64='pending',receipts=receipts,
    accepted=times,excluded=excluded,evidence_files=len(items),gap=gap))
write(out/'SHA256SUMS',''.join(sha(out/k)+'  '+k+'\n' for k in ['Evidence.sha256','Verified-results.md','verified.json']))
subprocess.run(['shasum','-a','256','-c','SHA256SUMS'],cwd=out,check=True)
print('PASS',len(items),'verified files',len(times),'jobs',gap,'seconds min separation')
