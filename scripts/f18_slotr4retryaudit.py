"""Reconcile both R4 desktop retries with the accepted automatic rollback disks."""
from core06_r4_public import *
from r4_recovery_log import verified_slots
from f18_vm import strict_fsck
from datetime import datetime
need(arch=='both' and pair()==auth(),'public signatures')
auto,prior=signed_job('auto','both')
need(sha(auto/'audit.json')==prior['audit'] and prior['reviewed']=='0199ce836e77345a8b63f2242546720085d56e52af9d8c18e3c1cda22b47c5a1','reviewed automatic recovery')
history=read(auto/'audit.json')['results']
attempts=sorted((read(f) for f in other.glob('slotr4retry-*-*/serial.json')),key=lambda j:j['start'])
accepted=[j for j in attempts if j['status']==0 and j['samples']>0 and not j['collisions']]
need(len(accepted)==2 and datetime.fromisoformat(accepted[0]['end'])<=datetime.fromisoformat(accepted[1]['start']),'retry isolation')
excluded=[j['task'] for j in attempts if j not in accepted]
jobs={}
files={}
results={}
lines=[]
def retain(f):
    need(f.resolve()==f and f.is_file() and f.stat().st_size<64*1024**2,'evidence record')
    key=os.path.relpath(f,out)
    files[key]=sha(f)
    return files[key]
for cpu,label in [('arm64','ARM64'),('amd64','x86-64')]:
    job,v=signed_job('retry',cpu)
    back,r=signed_job('back',cpu)
    seal,s=signed_job('seal',cpu)
    jobs[cpu]=job.name
    base_record=history[cpu]
    need(v['parent']==prior['jobs'][cpu]==back.name and v['rollback_audit']==prior['audit']
         and v['physical_arm64']=='pending' and v['request']==request_id and v['recovered_stamp']==r['disk']
         and v['chain'][5:]==r['chain']==base_record['chain'],'recovered parent')
    need(v['seal']==r['seal']==seal.name and v['signature']==auth()[cpu]['signature']==r['signature']
         and v['rescue']==r['rescue']==s['sealed']['sha256'] and v['bundle']==baseline['assets'][update(cpu)]==r['bundle']
         and v['manifest']==r['manifest']==refs[cpu]['update']['manifest_sha256'],'signed media')
    need(v['roots']==r['recovered']==r['original']==base_record['roots'] and
         v['roots']['B']['prefix_sha256']==refs[cpu]['root_sha256'] and
         v['roots']['A']['partition_sha256']==s['partition'] and v['notes']==r['notes']==base_record['notes']
         and v['binding']==r['binding']==base_record['binding'],'root and note lineage')
    disks=list(map(Path,v['chain']))
    need(stable(disks[0])==v['disk'] and stable(disks[5])==r['disk'] and
         stable(scratch/seal.name/media(cpu))==s['stamp'] and stable(scratch/seal.name/update(cpu))==s['update_stamp'],'untouched inputs')
    for f in (job/'verified.json',job/'serial.json',back/'verified.json',seal/'verified.json',*docs(cpu)):retain(f)
    path=job/cpu
    reference_roots=reference(cpu)[1]
    expected={'retry':'A','retry-B':'B','ordinary-1':'B','ordinary-2':'B'}
    need(expected==v['verified_boots'],'guard coverage')
    for folder,order in expected.items():
        txt=(path/folder/'boot.log').read_text(errors='replace')
        verified_slots(txt,order,reference_roots)
        slot=order[0]
        try:verified_slots(txt.replace(reference_roots[slot],'0'*64),order,reference_roots)
        except ValueError:pass
        else:raise ValueError('incorrect root digest accepted')
    need({str(f.relative_to(path)):retain(f) for f in path.rglob('*') if f.is_file()}==v['logs'],'log and screenshot readback')
    prep=trace(path/'clear-fault.log',['ZUNO_RESCUE_FS VERIFIED device=/dev/vda3 passes=5','ZUNO_RESCUE_READY arch='+cpu,
               'GRUB_CONFIG_RESTORED_RECOVERED_ENV_PRESERVED','STEP_RC=0','reboot: Power down'])
    strict_fsck(prep,'C2ROOT')
    stage=boot(path/'retry','A','1.3.10',['ZUNO_UPDATE_UI FILES count=1','ZUNO_UPDATE_UI SUBMITTED',
        'INSTALL_WORKER_BEGIN active=A bundle=managed-alpha-update.raucb',
        'ZUNO_TRUST VERIFIED manifest_sha256='+v['manifest']+' payload_verity=1',
        'INSTALL_WORKER_COMPLETE verified_exit=0','ZUNO_UPDATE_UI READY'])
    need(stage.count('ZUNO_UPDATE_UI SUBMITTED')==stage.count('INSTALL_WORKER_BEGIN')==1 and
         'update verified' in (path/'retry/ready.txt').read_text().lower(),'one visible verified submission')
    for phase in ('retry-B','ordinary-1','ordinary-2'):
        d=path/phase
        t=boot(d,'B','1.3.19')
        need(t.count('CONFIRM_MARKED slot=B')==1 and t.index('CONFIRM_MARKED slot=B')<t.index('HEALTHY slot=B')
             and 'INSTALL_WORKER_BEGIN' not in t and 'reboot: Restarting system' not in t,'confirmed B')
        if phase=='retry-B':
            need('Requested from slot A' in (d/'system.txt').read_text(),'source displayed')
        else:
            need(t.count('DOCUMENT_OPEN bytes=')>=2 and all((d/(n+'.png')).stat().st_size>0 for n in ('maple','willow')),'both file previews')
    results[cpu]=dict(parent=back.name,roots=v['roots'],notes=v['notes'],binding=v['binding'],manifest=v['manifest'],
        chain=v['chain'],signature=v['signature'],bundle=v['bundle'],disk=v['disk'])
    lines.append(f'| {label} | 1 | 1.3.19 B | 2/2 | Both matched | [Retry](../{job.name}/{cpu}/retry/boot.log) · [B login](../{job.name}/{cpu}/retry-B/boot.log) · [Checks](../{job.name}/verified.json) |')
    print('PASS',cpu,'accepted recovery disk, signed retry, B confirmation, both Files boots and partition readback')
need(set(jobs.values())=={j['task'] for j in accepted},'accepted jobs')
write(out/'evidence.sha256',''.join(f'{files[k]}  {k}\n' for k in sorted(files)))
write(out/'audit.json',dict(jobs=jobs,attempts=attempts,results=results,evidence=sha(out/'evidence.sha256'),request=request_id,rollback=prior['audit']))
write(out/'Verified-results.md','\n'.join([
    '# CORE-06 · ZunoOS 1.3.19 R4 desktop retry after automatic rollback','',
    '**Both QEMU guests passed.** The recovered 1.3.10 slot A submitted the update through the desktop picker. Slot B confirmed 1.3.19 before login and stayed active on two more boots.','',
    '| Guest | Submissions | Confirmed | Further B boots | A and B hashes | Evidence |','|---|---:|---|---:|---|---|',*lines,'',
    '## Recovery and verification','',
    'Each run started from its accepted automatic rollback disk on Seagate. The signed rescue system compared the injected B service mask with the known test configuration and restored the original boot configuration on a fresh copy. It preserved the recovered boot order and counters byte for byte. The original recovery disks remained unchanged.',
    '',
    'Each guest verified the update manifest and payload, showed the verified update in the picker and booted B without a second submission. On each additional boot Files reopened maple.txt and willow.txt with matching previews. Complete root partition hashes matched the recovery records. The B payload matched the signed update.',
    '',
    'The boot guard verified both roots on recovery and each retry boot before unlock. A changed digest in a copy of each trace failed the audit. The fixed guard applies to this A/B pair. The earlier ARM64 firmware and GRUB console warnings remain open.','',
    'The signed R4 rescue templates use the original signed 1.3.19 updates from the authenticated R3 index. A separate R4 release index has not been signed. Physical ARM64 and Beta admission remain pending. No publication or deployment.',
    '',
    'The shared queue serialized QEMU, media verification and disk comparisons. Accepted attempts recorded no overlap. Excluded attempts — '+(', '.join(excluded) or 'none')+'.',
    '', '[Retry audit](audit.json) · [Evidence hashes](evidence.sha256) · [Queue receipt](serial.json) · [Automatic rollback](../'+auto.name+'/Verified-results.md)','']))
signed_receipt(reviewed='0199ce836e77345a8b63f2242546720085d56e52af9d8c18e3c1cda22b47c5a1',jobs=jobs,report=sha(out/'Verified-results.md'),audit=sha(out/'audit.json'),excluded=excluded)
print('PASS',out/'Verified-results.md')
