"""Reconcile public signatures, logs, storage identity and signed R3 checks."""
from core06_r3_public import *
from datetime import datetime
need(arch=='both' and pair()==auth(),'signature replay')
phases=('seal','clean','memory','picker','revert')
jobs=[prior_job('auth','both')[0]]
rows=[]
links=[]
evidence={}
results={}
for cpu,label in [('arm64','ARM64'),('amd64','x86-64')]:
    pairs=[prior_job(k,cpu) for k in phases]
    stages=[v[0] for v in pairs]
    jobs+=stages
    seal,clean,memory,picker,revert=stages
    s,c,m,p,r=[v[1] for v in pairs]
    for j,v in pairs:
        need(v['request']==request_id and v['physical_arm64']=='pending','scope')
    need(s['signer']==auth()[cpu] and sha(seal/'seal.log')==s['log'],'seal')
    for v in (c,m,p,r):
        need(v['seal']==seal.name and v['rescue']==s['sealed']['sha256'] and v['signature']==s['signer']['signature']
             and v['binding']==c['binding'] and v['notes']==runs[cpu]['receipt']['notes'],'R3 provenance')
    need(c['fresh'] and c['export_bytes']==9332326400 and c['pin']==s['signer']['pin'] and c['fsck_passes']==[5,5]
         and m['parent']==p['parent']==clean.name and r['parent']==picker.name,'clean chain')
    for n,h in c['logs'].items():
        log=clean/cpu/(n+'.log')
        need(sha(log)==h,'installation log')
        strict_fsck(log.read_text(errors='replace'),'C2ROOT')
    trace(clean/cpu/'install.log',['RESCUE_PIN_VERIFIED arch='+cpu+' sha256='+c['pin'],'M12_INSTALL_COMPLETE',
        'PROVISION_RC=0','BINDING_CREATED sha256='+c['binding'],c['binding']+'  installed.binding','FULL_EXPORT_MATCH'])
    rescue=scratch/seal.name/media(cpu)
    bundle=scratch/seal.name/update(cpu)
    need(stable(rescue)==s['stamp'] and stable(bundle)==s['update_stamp'] and
         measure(rescue)==s['sealed'] and sha(bundle)==s['bundle']==p['bundle']==m['bundle']==assets[update(cpu)],'input readback')
    for job,val,name in [(clean,c,'cold'),(memory,m,'recovered'),(picker,p,'read-files'),(revert,r,'files-A')]:
        disk=scratch/job.name/cpu/(name+'.qcow2')
        need(stable(disk)==val['disk'],'accepted disk')
        subprocess.run(['qemu-img','check','-q','-f','qcow2',disk],check=True)
    need(s['partition']==c['initial_A']['partition_sha256'] and
         c['initial_A']==m['A']==p['initial_A']==r['restored_A'] and
         p['confirmed_B']==r['retained_B'] and p['confirmed_B']['prefix_sha256']==refs[cpu]['root_sha256']
         and p['manifest']==refs[cpu]['update']['manifest_sha256'] and r['picker_review_cancel'],'slots and rollback')
    need(sha(memory/'worker.json')==m['monitor'] and sha(memory/'interruption.json')==m['cut'],'measurements')
    metrics=read(memory/'worker.json')
    interrupted=read(memory/'interruption.json')
    log=memory/cpu/'baseline/control.log'
    need(metrics['trace']==sha(log) and metrics['updater']==s['worker'] and metrics['result']==0 and
         not metrics['killed'] and metrics['monitor']==sha(scripts/'slotmem-monitor.sh'),'worker evidence')
    raw=log.read_text(errors='replace').replace('\r','')
    samples=[list(map(int,l.split()[1:])) for l in raw.splitlines() if re.fullmatch(r'MEM( \d+){10}',l)]
    maxima=list(map(max,zip(*samples)))
    old=runs[cpu]['original']
    need(len(samples)==m['samples'] and maxima[1]==m['peak']<old['peak_bytes'] and maxima[0]==bundle.stat().st_size
         and maxima[-3:]==[m['high_events'],0,0] and m['limits']==['33554432','67108864'],'observed memory')
    need(sha(memory/cpu/'cut/control.log')==interrupted['cut_log'] and interrupted['manifest']==p['manifest']
         and interrupted['recovered_A']==p['initial_A'] and interrupted['after']==[interrupted['target'][0],interrupted['before'][1]]
         and interrupted['before'][0]!=interrupted['after'][0] and interrupted['after'][1]!=interrupted['target'][1],'partial B')
    trace(picker/cpu/'first-update/boot.log',['ZUNO_UPDATE_UI SUBMITTED','ZUNO_TRUST VERIFIED manifest_sha256='+p['manifest'],'INSTALL_WORKER_COMPLETE','ZUNO_UPDATE_UI READY'])
    trace(picker/cpu/'first-update-B/boot.log',['GRUB_SELECT slot=B','CONFIRM_MARKED slot=B','HEALTHY slot=B version=1.3.19','LOGIN_ACTIVE'])
    trace(revert/cpu/'operator/control.log',['HEALTHY slot=B version=1.3.19','ORDER=A B'])
    trace(revert/cpu/'files-A/boot.log',['HEALTHY slot=A version=1.3.10','LOGIN_ACTIVE','DOCUMENT_OPEN','DOCUMENT_OPEN','reboot: Power down'])
    rows.append(f"| {label} | {old['peak_bytes']/1048576:.2f} | {m['peak']/1048576:.2f} | {len(samples)} | {m['high_events']} | {old['max_events']} → {m['max_events']} | {m['kills']} |")
    links.append('**'+label+'**  '+' · '.join(f'[{phase}](../{j.name}/verified.json)' for phase,j in zip(phases,stages)))
    results[cpu]=dict(prior=old,measured=m,template=s['signer'],rescue=s['sealed'],update=s['bundle'],A=r['restored_A'],B=r['retained_B'],notes=r['notes'],binding=c['binding'])
    print('PASS',cpu,'signature, media readback, memory, recovery and rollback')
attempts=sorted([read(p) for stage in ('auth',*phases) for p in other.glob('slotr3'+stage+'-*/serial.json')],key=lambda x:x['start'])
accepted=[a for a in attempts if a['status']==0 and not a['collisions'] and a['samples']>0]
need({a['task'] for a in accepted}=={j.name for j in jobs} and len(accepted)==11,'complete checks')
for a,b in zip(accepted,accepted[1:]):
    need(datetime.fromisoformat(a['end'])<=datetime.fromisoformat(b['start']),'serialization')
excluded=[a['task'] for a in attempts if a not in accepted]
for job in jobs:
    for f in job.rglob('*'):
        if f.is_file() and f.suffix in ('.json','.log','.txt','.png'):
            need(f.resolve()==f and f.stat().st_size<64*1024*1024,'bounded evidence')
            evidence[os.path.relpath(f,out)]=sha(f)
write(out/'evidence.sha256',''.join(f'{evidence[k]}  {k}\n' for k in sorted(evidence)))
write(out/'audit.json',dict(architectures=results,attempts=attempts,accepted=[j.name for j in jobs],excluded=excluded,request=request_id,
      parent_index=ip,parent_cms=cp,prior_review=review_hash,evidence=sha(out/'evidence.sha256')))
write(out/'Verified-results.md','\n'.join([
    '# CORE-06 · ZunoOS 1.3.19 R3 signed installer verification','',
    '**QEMU only.** Both targets passed clean installation, updater memory checks, interrupted-write recovery, the signed desktop update and operator rollback. Physical ARM64 and Beta admission remain pending.','',
    '## Installation and rollback','',
    'The enrolled rescue certificate and revocation list verified both new signatures. Swapped and altered documents were refused. Each guest verified its new signed template on a fresh Seagate copy. The existing 1.3.19 updates came from the authenticated R2 index. This check does not provide an R3 release-index signature.','',
    'Each installer provisioned a blank encrypted virtual disk, read back its recovery binding and compared all 9,332,326,400 exported bytes. Both rescue boots completed five filesystem passes. The starting desktop was 1.3.10 A with the repaired worker. Files saved two notes and reopened them after a cold boot.','',
    'On a separate child we stopped QEMU during a verified partial B write. The early block matched the incoming payload and the late block still held its previous bytes. A recovered with its entire partition unchanged and both notes visible. This simulated a stopped VM with the guest synced.','',
    'On a fresh branch the desktop picker submitted the signed update once. B confirmed 1.3.19 before healthy login. Both notes reopened. Operator rollback from B returned to A, the picker opened and cancelled, both notes reopened after a cold boot and both partition hashes matched. Failed-boot automatic fallback is a separate scenario.','',
    '## Updater service memory','',
    '| QEMU target | R2 peak MiB | R3 peak MiB | R3 samples | Soft-limit events | Hard-limit events R2 → R3 | R3 OOM kills |',
    '|---|---:|---:|---:|---:|---:|---:|',*rows,'',
    'These are sampled service memory.current values including charged file cache in a 3 GiB guest. The monitor sampled about every 0.2 seconds during a separate full update. R2 numbers come from the prior controlled run on each target. R3 used a 32 MiB soft threshold and 64 MiB hard limit. Soft events reflect memory reclaim. An instantaneous peak between samples could be higher.','',
    '## Evidence','',*links,'',
    'The shared queue serialized image reads, hashing and guest runs. No overlap was recorded for accepted jobs. Excluded attempts — '+(', '.join(excluded) or 'none')+'.',
    '', '[Audit and measurements](audit.json) · [Evidence hashes](evidence.sha256) · [Queue receipt](serial.json) · [Signature verification](../'+jobs[0].name+'/verified.json)','',
    'No publication, deployment or physical ARM64 testing. Remaining release checks include independent review and qualification of a signed R3 index.','']))
finish(request=request_id,report=sha(out/'Verified-results.md'),audit=sha(out/'audit.json'),inputs=len(accepted),excluded=excluded)
print('PASS signed R3 scope',out/'Verified-results.md')
