"""Reconcile public signatures, logs, storage identity and signed R4 checks."""
from core06_r4_public import *
from datetime import datetime
need(arch=='both' and pair()==auth(),'signature replay')
phases=('seal','clean','picker','integrity','revert')
jobs=[signed_job('auth','both')[0]]
rows=[]
links=[]
evidence={}
results={}
for cpu,label in [('arm64','ARM64'),('amd64','x86-64')]:
    pairs=[signed_job(k,cpu) for k in phases]
    stages=[v[0] for v in pairs]
    jobs+=stages
    seal,clean,picker,fault,revert=stages
    s,c,p,m,r=[v[1] for v in pairs]
    for j,v in pairs:
        need(v['request']==request_id and v['physical_arm64']=='pending','scope')
    need(s['signer']==auth()[cpu] and sha(seal/'seal.log')==s['log'],'seal')
    for v in (c,m,p,r):
        need(v['seal']==seal.name and v['rescue']==s['sealed']['sha256'] and v['signature']==s['signer']['signature']
             and v['binding']==c['binding'] and (v is m or v['notes']==salvage['hashes']),'R4 provenance')
    need(c['fresh'] and c['export_bytes']==9332326400 and c['pin']==s['signer']['pin'] and c['fsck_passes']==[5,5]
         and p['parent']==clean.name and r['parent']==picker.name,'clean chain')
    for n,h in c['logs'].items():
        log=clean/cpu/(n+'.log')
        need(sha(log)==h,'installation log')
        strict_fsck(log.read_text(errors='replace'),'C2ROOT')
    trace(clean/cpu/'install.log',['RESCUE_PIN_VERIFIED arch='+cpu+' sha256='+c['pin'],'M12_INSTALL_COMPLETE',
        'PROVISION_RC=0','BINDING_CREATED sha256='+c['binding'],c['binding']+'  installed.binding','FULL_EXPORT_MATCH'])
    rescue=scratch/seal.name/media(cpu)
    bundle=scratch/seal.name/update(cpu)
    need(stable(rescue)==s['stamp'] and stable(bundle)==s['update_stamp'] and
         measure(rescue)==s['sealed'] and sha(bundle)==s['bundle']==p['bundle']==baseline['assets'][update(cpu)],'input readback')
    for job,val,name in [(clean,c,'cold'),(picker,p,'read-files'),(revert,r,'files-A')]:
        disk=scratch/job.name/cpu/(name+'.qcow2')
        need(stable(disk)==val['disk'],'accepted disk')
        subprocess.run(['qemu-img','check','-q','-f','qcow2',disk],check=True)
    need(s['partition']==c['initial_A']['partition_sha256'] and
         c['initial_A']==p['initial_A']==r['restored_A'] and
         p['confirmed_B']==r['retained_B'] and p['confirmed_B']['prefix_sha256']==refs[cpu]['root_sha256']
         and p['manifest']==refs[cpu]['update']['manifest_sha256'] and r['picker_review_cancel'],'slots and rollback')
    need(m['build']==s['build'] and m['parent']==picker.name and sha(fault/'fixtures.log')==m['fixtures']
         and m['recipe']==sha(scripts/'core06-guard-faults.sh'),'fixture binding')
    roots=reference(cpu)[1]
    expected={'damaged':'digest','wrong':'slot-device','missing':'missing-verifier','short':'verifier-error'}
    need(set(m['refused'])==set(expected),'all faults')
    for mode,reason in expected.items():
        f=fault/cpu/(mode+'.log')
        need(sha(f)==m['refused'][mode]['log'] and reason==m['refused'][mode]['reason'],'refusal log')
        fallback=mode in ('damaged','wrong')
        t=trace(f,['GRUB_SELECT slot=B','ZUNO_ROOT REFUSED reason='+reason,'ZUNO_ROOT BLOCKED before_mount=1',
                  'GRUB_SELECT slot=A','ZUNO_ROOT VERIFIED slot=A bytes=1073741824 sha256='+roots['A'] if fallback
                  else 'NO_BOOTABLE_SLOT recovery_media_required=1'])
        need('ZUNO_ROOT VERIFIED slot=B' not in t and 'M12_ENCRYPTED_STATE_UNLOCKED' not in t and
             t.count('ZUNO_ROOT BLOCKED')==(1 if fallback else 2),'fail closed')
    for j,v,slots in [(clean,c,'AA'),(picker,p,'ABB'),(revert,r,'BAA')]:
        need(len(v['verified_boots'])==len(slots),'boot count')
        for (rel,h),slot in zip(v['verified_boots'].items(),slots,strict=True):
            l=j/cpu/rel
            need(l.resolve().is_relative_to(j) and sha(l)==h,'desktop trace')
            size=2**30 if slot=='A' else roots['size']
            z=trace(l,['GRUB_SELECT slot='+slot,f'ZUNO_ROOT VERIFIED slot={slot} bytes={size} sha256={roots[slot]}',
                       'Running /scripts/local-bottom','M12_ENCRYPTED_STATE_UNLOCKED','HEALTHY slot='+slot,'reboot: Power down'])
            need(not re.search('fsck.squashfs|ZUNO_ROOT REFUSED|ZUNO_ROOT BLOCKED|SQUASHFS error',z),'ordinary guard')
            if rel in ('cold/boot.log','read-files/boot.log','files-A/boot.log'):
                trace(l,['LOGIN_ACTIVE','DOCUMENT_OPEN bytes=24','DOCUMENT_OPEN bytes=22','reboot: Power down'])
    trace(picker/cpu/'first-update/boot.log',['ZUNO_UPDATE_UI SUBMITTED','ZUNO_TRUST VERIFIED manifest_sha256='+p['manifest'],'INSTALL_WORKER_COMPLETE','ZUNO_UPDATE_UI READY'])
    trace(picker/cpu/'first-update-B/boot.log',['GRUB_SELECT slot=B','CONFIRM_MARKED slot=B','HEALTHY slot=B version=1.3.19','LOGIN_ACTIVE'])
    trace(revert/cpu/'operator/control.log',['HEALTHY slot=B version=1.3.19','ORDER=A B'])
    trace(revert/cpu/'files-A/boot.log',['HEALTHY slot=A version=1.3.10','LOGIN_ACTIVE','DOCUMENT_OPEN','DOCUMENT_OPEN','reboot: Power down'])
    links.append('**'+label+'**  '+' · '.join(f'[{phase}](../{j.name}/verified.json)' for phase,j in zip(phases,stages)))
    results[cpu]=dict(integrity=m['refused'],verified_logs=[c['verified_boots'],p['verified_boots'],r['verified_boots']],template=s['signer'],rescue=s['sealed'],update=s['bundle'],A=r['restored_A'],B=r['retained_B'],notes=r['notes'],binding=c['binding'])
    print('PASS',cpu,'signature, media readback, integrity, recovery and rollback')
attempts=sorted([read(p) for stage in ('auth',*phases) for p in other.glob('slotr4'+stage+'-*/serial.json')],key=lambda x:x['start'])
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
      parent_index=ipin,parent_cms=cpin,prior_review=audit4,evidence=sha(out/'evidence.sha256')))
write(out/'Verified-results.md','\n'.join([
    '# CORE-06 · ZunoOS 1.3.19 R4 signed installer verification','',
    '**QEMU only.** Both architectures completed a blank installation, pre-mount checks, a signed desktop update to B and an operator rollback to A. Physical ARM64 is pending. This is not Beta approval.','',
    '| Target | Blank encrypted install | Signed B | Integrity faults | Restored A |',
    '|---|---|---|---|---|',
    '| ARM64 | 1.3.10 | 1.3.19 | 4/4 blocked | 1.3.10 |',
    '| x86-64 | 1.3.10 | 1.3.19 | 4/4 blocked | 1.3.10 |','',
    '## What was verified','',
    'Both rescue signatures matched the R4 request, pinned enrollment, certificate chain and revocation list. Swapped and modified documents failed. Each guest verified its template before installing. The existing 1.3.19 update bundles matched the signed R3 inventory. These checks do not sign the entire R4 release index.',
    'Each installation used new Seagate virtual disks. Rescue verified its own filesystem in five passes. The binding was read back and all 9,332,326,400 bytes of each exported installation were compared. The first A boot saved maple.txt and willow.txt. Files reopened both on a cold boot, on B and again after rollback.',
    'The desktop picker submitted the signed update once. The updater verified the manifest and payload. B confirmed before login. A separate test child selected A from B using RAUC and restored the original GRUB configuration before ordinary boot. The restored picker opened and cancelled without installing. Both root partition hashes matched across rollback.',
    '## SquashFS guard','',
    'The review checked 16 successful root verifications across both architectures, including two instrumented B boots for operator rollback. The logs show the selected root digest before mount and encrypted state access. A covers its full 1 GiB partition. B covers the signed payload length. Full disk partition digests were also compared independently across rollback.',
    'Four children per architecture exercised failures. A changed B byte and incorrect slot binding each blocked B before mount and reached the verified A unlock prompt. Missing verifier and interrupted reader blocked both slots and required recovery. No unlock was attempted on the fault copies. These checks do not establish full automatic recovery to the desktop after a failed update.',
    'No fsck.squashfs warning appeared on the 16 successful boot paths. The guard is specific to these root payloads. Future updates need authenticated replacement metadata. A trusted boot chain remains necessary to protect the verifier itself.',
    '','## Diagnostics and limits','',
    'ARM64 rescue still reports firmware image-start and GRUB serial lookup errors before reaching the usable console. The x86-64 sealing run reported a partition probe on the small, read-only CMS drive (vdb). Its exact signature bytes were checked in the guest. The separate fixture builder may skip checking its own temporary root. None of those messages were used as evidence of installer or desktop integrity.',
    'The shared queue serialized QEMU, offline hashing and image checks. Accepted jobs had no detected overlap. Excluded attempts: '+(', '.join(excluded) or 'none')+'.',
    '','## Evidence','',*links,'',
    '[Audit and hashes](audit.json) · [Evidence inventory](evidence.sha256) · [Queue record](serial.json) · [Public signature verification](../'+jobs[0].name+'/verified.json)','',
    'Unpublished. Pending work includes full failed-boot recovery, desktop retry, release-index signing, independent review and physical ARM64.','']))
signed_receipt(report=sha(out/'Verified-results.md'),audit=sha(out/'audit.json'),inputs=len(accepted),excluded=excluded)
print('PASS signed R4 scope',out/'Verified-results.md')
