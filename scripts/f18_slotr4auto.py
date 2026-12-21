"""Review automatic fallback independently of the successful B and manual rollback branches."""
from core06_r4_public import *
from r4_recovery_log import verified_slots
from datetime import datetime
from f18_vm import strict_fsck
from r3_fallback_log import validate_fallback
need(arch=='both' and pair()==auth(),'signed R4 evidence')
trial=runpy.run_path(str(scripts/'test-picker-1312-auto-rollback.py'))
review_job,proof=signed_job('review','both')
need(sha(review_job/'audit.json')==proof['audit']=='0199ce836e77345a8b63f2242546720085d56e52af9d8c18e3c1cda22b47c5a1','R4 audit')
reviewed=read(review_job/'audit.json')['architectures']
attempts=sorted([read(p) for p in other.glob('slotr4back-*-*/serial.json')],key=lambda j:j['start'])
active=[j for j in attempts if not j['collisions'] and j['status']==0 and j['samples']>0]
need(len(active)==2 and datetime.fromisoformat(active[0]['end'])<=datetime.fromisoformat(active[1]['start']),'queue intervals')
excluded=[j['task'] for j in attempts if j not in active]
jobs={}
results={}
files={}
lines=[]
def retain(path):
    need(path.resolve()==path and path.is_file() and path.stat().st_size<64*1024**2,'evidence file')
    h=sha(path)
    files[os.path.relpath(path,out)]=h
    return h
def negative_controls(t):
    invalid={'second failure':t+'HEALTH_FAILED slot=A',
             'failure on A':t.replace('HEALTH_FAILED slot=B','HEALTH_FAILED slot=A'),
             'missing failure':t.replace('HEALTH_FAILED','MISSED'),
             'confirmed B':t+'CONFIRM_MARKED slot=B',
             'filesystem failure':t+'File system check failed',
             'loop to B':t.replace('GRUB_SELECT slot=A','GRUB_SELECT slot=B'),
             'missing restart':t.replace('reboot: Restarting system',''),
             'out of memory':t+'oom-kill'}
    for label,raw in invalid.items():
        try:validate_fallback(raw)
        except ValueError:continue
        raise ValueError('Missed fault '+label)
    return list(invalid)
rejected={}
for j in excluded:
    retain(other/j/'console.log')
    retain(other/j/'serial.json')
for cpu,label in [('arm64','ARM64'),('amd64','x86-64')]:
    job,v=signed_job('back',cpu)
    prev,p=signed_job('picker',cpu)
    seal,s=signed_job('seal',cpu)
    jobs[cpu]=job.name
    pub=auth()[cpu]
    roots=dict(A=p['initial_A'],B=p['confirmed_B'])
    old=reviewed[cpu]
    need(v['parent']==prev.name and v['staged_stamp']==p['staged'] and v['seal']==seal.name and v['reviewed']==proof['audit']
         and v['request']==request_id and v['physical_arm64']=='pending' and v['signature']==pub['signature']
         and v['rescue']==old['rescue']['sha256']==s['sealed']['sha256'] and v['bundle']==baseline['assets'][update(cpu)]
         and v['manifest']==refs[cpu]['update']['manifest_sha256'],'signed media and lineage')
    need(v['binding']==p['binding']==old['binding'] and v['notes']==p['notes']==old['notes']
         and roots==v['original']==v['recovered']==dict(A=old['A'],B=old['B'])
         and roots['A']['partition_sha256']==s['partition'] and roots['B']['prefix_sha256']==refs[cpu]['root_sha256'],'recovered roots')
    path=job/cpu
    reference_roots=reference(cpu)[1]
    expected={'fallback':'BA','cold-boot':'A','files-A':'A'}
    need(expected==v['verified_boots'],'guard coverage')
    for folder,order in expected.items():
        txt=(path/folder/'boot.log').read_text(errors='replace')
        verified_slots(txt,order,reference_roots)
        slot=order[0]
        try:verified_slots(txt.replace(reference_roots[slot],'0'*64),order,reference_roots)
        except ValueError:pass
        else:raise ValueError('incorrect root digest accepted')
    for f in (job/'serial.json',job/'verified.json',prev/'verified.json',seal/'verified.json',*docs(cpu)):
        retain(f)
    need({str(f.relative_to(path)):retain(f) for f in path.rglob('*') if f.is_file()}==v['logs'],'evidence readback')
    fixture=trace(path/'fixture.log',['ZUNO_RESCUE_FS VERIFIED device=/dev/vda3 passes=5','ORDER=B A','B_OK=1','B_TRY=0','SIGNED_B_TRIAL_SESSION_FAULT_ARMED','STEP_RC=0','reboot: Power down'])
    strict_fsck(fixture,'C2ROOT')
    trial['audit_boot_logs'](path,trial_version='1.3.19')
    rejected[cpu]=negative_controls(validate_fallback((path/'fallback/boot.log').read_text(errors='replace')))
    for phase in ('fallback','cold-boot','files-A'):
        actions=['DOCUMENT_OPEN','DOCUMENT_OPEN'] if phase=='files-A' else ['TRUST_REFUSED inactive_slot_untouched=1','ZUNO_UPDATE_UI REFUSED']
        log=path/phase/'boot.log'
        t=validate_fallback(log.read_text(errors='replace')) if phase=='fallback' else trace(log,
             ['GRUB_SELECT slot=A','CONFIRM_MARKED slot=A','HEALTHY slot=A version=1.3.10','LOGIN_ACTIVE',*actions,'reboot: Power down'])
        need(t.count('GRUB_SELECT slot=')==1+int(phase=='fallback') and 'CONFIRM_MARKED slot=B' not in t and 'HEALTHY slot=B' not in t
             and t.index('LOGIN_ACTIVE')>t.index('GRUB_SELECT slot=A') and '1.3.10 | slot A' in (path/phase/'system.txt').read_text(),'boot and login')
    for name in ('maple','willow'):
        need((path/'files-A'/(name+'.png')).stat().st_size>0,'saved preview')
    chain=list(map(Path,v['chain']))
    need(stable(chain[0])==v['disk'] and [stable(d) for d in chain[-4:]]==v['source_stamps']
         and chain[-4]==scratch/prev.name/cpu/'first-update.qcow2' and stable(scratch/seal.name/media(cpu))==s['stamp']
         and stable(scratch/seal.name/update(cpu))==s['update_stamp'],'unchanged sources')
    results[cpu]=dict(roots=roots,notes=v['notes'],signature=pub['signature'],manifest=v['manifest'],chain=v['chain'],binding=v['binding'])
    lines.append(f'| {label} | B → A | A | A | Both matched | [Boot log](../{job.name}/{cpu}/fallback/boot.log) · [Checks](../{job.name}/verified.json) |')
    print('Verified automatic B failure, A recovery, cold persistence, picker and notes',cpu)
need(set(jobs.values())=={j['task'] for j in active},'accepted attempts')
write(out/'evidence.sha256',''.join(f'{files[k]}  {k}\n' for k in sorted(files)))
write(out/'audit.json',dict(jobs=jobs,attempts=attempts,results=results,rejected=rejected,evidence=sha(out/'evidence.sha256'),request=request_id))
write(out/'Verified-results.md','\n'.join([
    '# CORE-06 · ZunoOS 1.3.19 R4 automatic rollback','',
    '**Passed on both QEMU targets.** Slot B failed its first health check and rebooted without confirming. The bootloader returned to the repaired 1.3.10 slot A without an operator selecting it.','',
    '| Guest | First boot | Cold boot | Files boot | Slot hashes | Evidence |','|---|---|---|---|---|---|',*lines,'',
    '## What was tested','',
    'Each run began with the frozen disk immediately after the signed 1.3.19 desktop update, before the first B boot. The R4 rescue signatures and media hashes were rechecked against the prior signed installer evidence. The unchanged update bundles are covered by the authenticated R3 index. R4 release-index signing remains pending.',
    '',
    'On a disposable Seagate copy, only the B boot entry masked zuno-session.service. The test checked the original boot order and compared boot counters before and after arming the fault. Neither signed root was edited. Each guest selected B, reported one health failure, restarted once, then confirmed A and reached login. Neither guest confirmed B.',
    '',
    'After automatic recovery and again after a cold boot, the desktop picker reviewed and cancelled the valid bundle and refused an invalid one. On another A boot, Files reopened maple.txt and willow.txt with matching previews. Both complete root partition hashes matched before and after recovery. The original test disks and signed media remained unchanged.',
    '',
    '## Scope and evidence','',
    'The shared queue serialized image reads, hashes and QEMU runs. Accepted runs recorded no overlap. Excluded attempts — '+(', '.join(excluded) or 'none')+'.',
    'The fallback audit rejected eight altered log samples per architecture. Each selected root had to pass its own digest check before encrypted state access, including B before the injected session failure.',
    'The B-only fault remains confined to disposable test copies. Remove the fault on a new child before testing a retry. Physical ARM64, a signed R4 index and Beta admission remain pending.',
    '', '[Readback audit](audit.json) · [Evidence hashes](evidence.sha256) · [Review queue record](serial.json)','']))
signed_receipt(reviewed='0199ce836e77345a8b63f2242546720085d56e52af9d8c18e3c1cda22b47c5a1',jobs=jobs,report=sha(out/'Verified-results.md'),audit=sha(out/'audit.json'),excluded=excluded)
print('PASS',out/'Verified-results.md')
