"""Read back signed installation rollback and retry logs without modifying guest images."""
from core06_r3_index import *
from f18_vm import strict_fsck
from r3_fallback_log import validate_fallback

need(arch=='both' and pair()==auth(),'signed rescue checks')
sig,cpin=authenticate_r3()
doc=json.loads(blob,object_pairs_hook=verify['parse_object'])
checks={v['path']:v['sha256'] for v in doc['artifacts']}
source='inventory/source-inventory.json'
need(doc['candidate']==cid and sha(r3/source)==checks[source]==doc['source_inventory_sha256'],'signed inventory')
targets=read(r3/source)['architectures']
initial=good('slotr3livesummary','both')
need(sha(initial/'verification.json')=='e42fb672410809401524babbf93984170589cd3e5f537bd140ef90317d274bf0','prior review')
history=read(initial/'verification.json')
need(history['index']==ipin and history['cms']==cpin,'same signed candidate')
retry=task.startswith('slotr3liveretryaudit-')
stage='slotr3liveretry' if retry else 'slotr3liveback'
prev=good('slotr3liveauto','both') if retry else initial
cutoff=read(prev/'serial.json')['end']
jobs={}
files={}
results={}
lines=[]
attempts=sorted((read(f) for f in other.glob(stage+'-*-*/serial.json')),key=lambda x:x['start'])
excluded=[s['task'] for s in attempts if s['status'] or s['collisions'] or not s['samples']]
def retain(path):
    need(path.is_file() and path.resolve()==path and 0<=path.stat().st_size<64*1024**2,'small evidence files only')
    h=sha(path)
    files[os.path.relpath(path,out)]=h
    return h

def previews(d,notes):
    for name,content in [('maple','Silver clouds over water'),('willow','Amber leaves in autumn')]:
        filename=name+'.txt'
        need(content in ' '.join((d/filename).read_text().split()) and
             digest(content.encode())==notes[filename] and (d/(name+'.png')).stat().st_size>0,'saved note '+filename)
    t=(d/'boot.log').read_text(errors='replace')
    need(t.count('DOCUMENT_OPEN bytes=')>=2,'native Files readback')

def fallback_checks(path,v,p):
    fixture=trace(path/'fixture.log',['ZUNO_RESCUE_FS VERIFIED device=/dev/vda3 passes=5','ORDER=B A','B_OK=1',
        'B_TRY=0','SIGNED_B_TRIAL_SESSION_FAULT_ARMED','STEP_RC=0','reboot: Power down'])
    strict_fsck(fixture,'C2ROOT')
    runpy.run_path(str(scripts/'test-picker-1312-auto-rollback.py'))['audit_boot_logs'](path,trial_version='1.3.19')
    t=validate_fallback((path/'fallback/boot.log').read_text(errors='replace'))
    for anomaly in ('HEALTH_FAILED slot=A','CONFIRM_MARKED slot=B','File system check failed','oom-kill','HEALTHY slot=B'):
        try:validate_fallback(t+'\n'+anomaly)
        except ValueError:continue
        raise ValueError('False pass on '+anomaly)
    for phase in ('fallback','cold-boot','files-A'):
        d=path/phase
        t=(d/'boot.log').read_text(errors='replace')
        if phase!='fallback':
            trace(d/'boot.log',['GRUB_SELECT slot=A','CONFIRM_MARKED slot=A','HEALTHY slot=A version=1.3.10',
                                'LOGIN_ACTIVE','reboot: Power down'])
            need('HEALTH_FAILED' not in t and 'GRUB_SELECT slot=B' not in t,'cold A only')
        need(t.index('LOGIN_ACTIVE')>t.index('HEALTHY slot=A') and '1.3.10 | slot A' in (d/'system.txt').read_text(),'A login')
        if phase!='files-A':
            need('TRUST_REFUSED inactive_slot_untouched=1' in t and 'ZUNO_UPDATE_UI REFUSED' in t,'refusal')
    previews(path/'files-A',v['notes'])
    need(v['staged_stamp']==p['staged'] and v['recovered']==v['original'] and
         v['reviewed']==sha(initial/'verification.json') and v['picker_refusals']==2,'pre-confirmation source')
    return v['recovered']

def retry_checks(path,v,cpu):
    bjob=good('slotr3liveback',cpu)
    back=read(bjob/'verified.json')
    need(v['parent']==bjob.name and v['chain'][5:]==back['chain'] and v['roots']==back['recovered']
         and v['recovered_stamp']==back['disk']==stable(Path(back['chain'][0]))
         and v['rollback_audit']==sha(prev/'audit.json'),'accepted A parent')
    retain(bjob/'verified.json')
    prep=trace(path/'clear-fault.log',['ZUNO_RESCUE_FS VERIFIED device=/dev/vda3 passes=5','ZUNO_RESCUE_READY arch='+cpu,
        'GRUB_CONFIG_RESTORED_RECOVERED_ENV_PRESERVED','STEP_RC=0','reboot: Power down'])
    strict_fsck(prep,'C2ROOT')
    t=boot(path/'retry','A','1.3.10',['ZUNO_UPDATE_UI FILES count=1','ZUNO_UPDATE_UI SUBMITTED',
        'INSTALL_WORKER_BEGIN active=A bundle=managed-alpha-update.raucb',
        'ZUNO_TRUST VERIFIED manifest_sha256='+v['manifest']+' payload_verity=1',
        'INSTALL_WORKER_COMPLETE verified_exit=0','ZUNO_UPDATE_UI READY'])
    need(t.count('ZUNO_UPDATE_UI SUBMITTED')==t.count('INSTALL_WORKER_BEGIN')==1 and
         'update verified' in (path/'retry/ready.txt').read_text().lower(),'verified single retry')
    for phase in ('retry-B','ordinary-1','ordinary-2'):
        d=path/phase
        t=boot(d,'B','1.3.19')
        need(t.count('CONFIRM_MARKED slot=B')==1 and t.index('CONFIRM_MARKED slot=B')<t.index('HEALTHY slot=B')
             and 'INSTALL_WORKER_BEGIN' not in t and 'reboot: Restarting system' not in t,'ordinary B')
        if phase=='retry-B':need('Requested from slot A' in (d/'system.txt').read_text(),'source slot')
        else:previews(d,v['notes'])
    return v['roots']

for f in [initial/'verification.json',index_path,sigpath,r3/source]:retain(f)
if retry:
    retain(prev/'audit.json')
    retain(prev/'verified.json')
for cpu,label in [('arm64','ARM64'),('amd64','x86-64')]:
    job=good(stage,cpu)
    path=job/cpu
    jobs[cpu]=job.name
    v=read(job/'verified.json')
    serial=read(job/'serial.json')
    need(serial['task']==job.name and serial['start']>cutoff and serial['end']>=serial['start'],'serialized')
    cutoff=serial['end']
    p=history['results'][cpu]['picker']
    picker=good('slotr3livepicker',cpu)
    need(read(picker/'verified.json')==p and (retry or v['parent']==picker.name),'picker lineage')
    need(v['candidate']==cid and v['arch']==cpu and v['index']==ipin and v['cms']==cpin
         and v['physical_arm64']=='pending' and not v['release'] and v['binding']==p['binding']
         and v['notes']==p['notes'] and v['signature']==auth()[cpu]['signature']
         and v['rescue']==checks[media(cpu)] and v['bundle']==checks[update(cpu)]
         and v['manifest']==targets[cpu]['update']['manifest_sha256'],'signed media')
    for f in (job/'serial.json',job/'verified.json',job/'console.log',picker/'verified.json'):retain(f)
    need({str(f.relative_to(path)):retain(f) for f in path.rglob('*') if f.is_file()}==v['logs'],'same guest files')
    roots=retry_checks(path,v,cpu) if retry else fallback_checks(path,v,p)
    need(roots==dict(A=p['initial_A'],B=p['confirmed_B']) and
         roots['A']['partition_sha256']==targets[cpu]['rescue']['slot_a_partition_sha256']
         and roots['B']['prefix_sha256']==targets[cpu]['root_sha256'],'root hashes')
    chain=list(map(Path,v['chain']))
    need(stable(chain[0])==v['disk'] and chain[-4]==scratch/picker.name/cpu/'first-update.qcow2'
         and stable(chain[-4])==p['staged'],'unchanged disks')
    if not retry:need([stable(x) for x in chain[-4:]]==v['source_stamps'],'original inputs')
    results[cpu]=dict(roots=roots,notes=v['notes'],signature=v['signature'],manifest=v['manifest'],chain=v['chain'],
                      binding=v['binding'],boots=v['boots'],disk=v['disk'])
    phase='retry' if retry else 'fallback'
    lines.append(f"| [{label}](../{job.name}/verified.json) | {serial['start'][11:19]} | {serial['end'][11:19]} | 0 | Both matched | [Boot log](../{job.name}/{cpu}/{phase}/boot.log) |")
    print('PASS',label,phase,'boot sequence, notes and both slot hashes')
need(set(jobs.values())=={s['task'] for s in attempts if s['task'] not in excluded},'accepted attempts')
need(frozen_r3()==(frozen,pins) and sigpath.read_bytes()==sig,'unchanged release')
write(out/'evidence.sha256',''.join(f'{files[k]}  {k}\n' for k in sorted(files)))
for k,h in files.items():need(sha(out/k)==h,'readback '+k)
write(out/'audit.json',dict(index=ipin,cms=cpin,jobs=jobs,attempts=attempts,results=results,evidence=sha(out/'evidence.sha256')))
title='Picker retry after automatic recovery' if retry else 'Automatic rollback'
if retry:
    narrative=[
        'Each recovered A disk was preserved. On a new child the rescue tool checked and removed only the B fault, then compared the recovered boot order and counters byte for byte.',
        'Each 1.3.10 A desktop submitted one signed update through the picker. The updater verified the manifest and payload. B confirmed 1.3.19 before login and stayed healthy on two more boots. Files reopened both notes on each of those boots.',
        f'[Automatic rollback evidence](../{prev.name}/Verified-results.md)']
else:
    narrative=[
        'The signed R3 clean-install disks were copied using overlays before B was confirmed. Only B had zuno-session.service masked. Boot order and counters matched before and after fault insertion.',
        'Each guest selected B, reported one session health failure, restarted once, confirmed 1.3.10 A and reached login. Neither confirmed B. The picker reviewed and cancelled the valid update and refused an invalid bundle on A at recovery and again after a cold boot. Both notes reopened on another A boot.',
        'Five modified log examples per guest were rejected by the recovery checker. This tests a failed desktop session during startup. It does not simulate disk corruption or a kernel panic.']
write(out/'Verified-results.md','\n'.join([
    '# ZunoOS Managed Alpha 1.3.19 R3 · CORE-06','',f'## {title} · 2/2 QEMU targets passed','',
    '| Guest | Start (IST) | End (IST) | Overlaps detected | Slot hashes | Evidence |','|---|---|---|---:|---|---|',*lines,'',
    *[para+'\n' for para in narrative],
    'Files displayed “Silver clouds over water” in maple.txt and “Amber leaves in autumn” in willow.txt. Checks covered preview text and document length. Note hashes identify expected text. The full A and B partition hashes matched the earlier clean installation and B payload matched the signed inventory.',
    '',f'Release index SHA-256 `{ipin}`','',f'CMS SHA-256 `{cpin}`','',
    'The queue serialized QEMU and disk checks on Seagate. HD2 holds the evidence. Excluded attempts — '+(', '.join(excluded) or 'none')+'.',
    '', 'Physical ARM64 remains pending. Beta remains on hold. No publication or deployment.',
    '', '[Results and hashes](audit.json) · [Evidence checksums](evidence.sha256) · [Review queue record](serial.json)','']))
write(out/'verified.json',dict(candidate=cid,index=ipin,cms=cpin,arch=arch,jobs=jobs,audit=sha(out/'audit.json'),
      report=sha(out/'Verified-results.md'),checked=len(files),excluded=excluded,physical_arm64='pending',release=False))
