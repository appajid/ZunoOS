"""Recheck the signed 1.3.19 R2 package, evidence trail and private admission state."""
from core06_r2 import *
import release_readiness as checker
from f18_desktop import hash_root
from datetime import datetime
need(arch=='both','joint review')
e=other/'Rescue-1.3.19-R2'
ip='348265296fc1ba2c76ddac11f69853887cee45dd4b62562b2582ad72d3a3499c'
cp='3f7997d3d3b15888c387ffb5ed49e99a472551eab99d4e1b68eda2661b9d111f'
idx=verify['read_small'](r2/'release-index.json',verify['MAX_INDEX'])
sig=verify['read_small'](e/'release-index.cms',65536)
need(digest(idx)==ip and digest(sig)==cp and idx==(e/'Index-Offline-Signing/release-index.json').read_bytes(),'signed inputs')
verify['check_index_bytes'](openssl,idx,sig,trust,enrollment)
doc=json.loads(idx,object_pairs_hook=verify['parse_object'])
need((doc['candidate'],doc['version'],doc['channel'],doc['track'],doc['enrollment_sha256'])==
     (rid,'1.3.19','managed-alpha','qemu-alpha',enrollment),'release identity')
assets={a['path']:a['sha256'] for a in doc['artifacts']}
need(len(assets)==len(doc['artifacts'])==8 and set(verify['MEDIA'])<=set(assets),'coverage')
projection=dict(assets,**{'release-index.json':ip})
need((r2/'SHA256SUMS').read_text()==''.join(f'{projection[k]}  {k}\n' for k in sorted(projection)),'checksum projection')
for a in doc['artifacts']:
    p=r2/a['path']
    need(p.resolve()==p and p.is_relative_to(r2) and '..' not in p.parts and not p.stat().st_mode&0o222,'read-only asset')
    s=stamp(p)
    need(s[2]==a['bytes'] and sha(p)==a['sha256'] and stamp(p)==s,'asset '+a['path'])
    print('Verified',a['path'])
inv=read(r2/'inventory/source-inventory.json')
need(assets['inventory/source-inventory.json']==doc['source_inventory_sha256'] and
     inv['prior_index_sha256']==r1index and inv['prior_cms_sha256']==r1cms,'inventory')
_,old=parent_info()
need(all(assets[update(c)]==old[update(c)] and assets[media(c)]!=old[media(c)] for c in arches),'R1 / R2 delta')
# Recheck each prior evidence list in its original base directory. Some entries
# intentionally point at sibling jobs or the pinned public enrollment manifest.
seen={}
lists=[]
def retain(path):
    path=path.resolve()
    need((path.is_relative_to(other) or path==trust/'enrollment.txt') and path.is_file() and path.stat().st_size<64*2**20,'evidence '+str(path))
    h=sha(path)
    need(seen.setdefault(path,h)==h,'changed '+str(path))
    return h
def replay(path,root=None,expected=None,count=None):
    h=retain(path)
    if expected:need(h==expected,'list identity')
    rows=path.read_text().splitlines()
    need(rows and (count is None or len(rows)==count),'list size')
    entries=set()
    for line in rows:
        digest0,name=line.split('  ',1)
        p=((root or path.parent)/name).resolve()
        need(p not in entries and retain(p)==digest0,'listed digest '+name)
        entries.add(p)
    lists.append(dict(path=str(path.relative_to(other)),sha256=h,entries=len(rows)))
build_report=good('slotrbreport','both')
replay(build_report/'SHA256SUMS')
replay(build_report/'Evidence.sha256',other)
replay(e/'Index-Offline-Signing/SHA256SUMS',expected=result('kit','both')['kit_manifest'])
replay(e/'Signed-index-verification/SHA256SUMS',count=12)
for stage,folder in [('summary',e/'Clean-install'),('auto',good('slotrbauto','both')),('restoreaudit',good('slotrbrestoreaudit','both'))]:
    ref=result(stage,'both')
    need(ref['index']==ip and ref['cms']==cp,'audit identity')
    replay(folder/'SHA256SUMS',expected=ref['checksums'],count=ref['checked'])
print('Replayed',len(lists),'checksum lists,',len(seen),'distinct files including lists')
steps=('cms','clean','picker','revert','back','retry','disk','files','reject','cut')
shared=('stage','freeze','kit','report','replay','summary','auto','restoreaudit')
engineering=('make','boot','test','guard','install','check')
jobs={}
queue=[]
def register(step,cpu):
    p=good('slotrb'+step,cpu)
    jobs[step,cpu]=p
    meta=read(p/'serial.json')
    need(meta['task']==p.name and meta['samples']>0 and meta['status']==0 and not meta['collisions'],'monitor')
    queue.append(meta)
    for f in p.rglob('*'):
        if f.is_file():retain(f)
    return read(p/'verified.json')
for step in shared:register(step,'both')
need(result('replay','both')['old_signature_refused'] and result('freeze','both')['index']==ip,'freeze and anti-replay')
tasks=[]
records={}
headroom={}
screens=[]
def sequence(log,markers):
    pos=0
    for m in markers:pos=log.index(m,pos)+len(m)
def readlog(p):
    raw=p.read_text(errors='replace').replace('\r','')
    need(not re.search(r'File system check failed|fsck exited|Kernel panic|Oops:|I/O error|EXT4-fs error|SQUASHFS error|oom-kill|Memory cgroup out of memory|Out of memory: Killed process|worker query timed out|ZUNO_RESCUE_FS REFUSED',raw),'log '+str(p))
    return raw
for cpu in arches:
    ref=inv['architectures'][cpu]
    rescue=assets[media(cpu)]
    bundle=assets[update(cpu)]
    man=ref['update']['manifest_sha256']
    need(ref['rescue']['sealed_installer_sha256']==rescue and ref['update']['bundle_sha256']==bundle,'media identities')
    lab={s:register(s,cpu) for s in engineering}
    need(lab['make']['sha256']==rescue and lab['check']['index']==ip and lab['check']['artifact_readback'] and
         all(lab[s]['rescue']==rescue for s in ('boot','guard','test','install')),'rebuild identity')
    need(lab['test']['bindings']==30 and lab['test']['invalid_refused'] and lab['test']['overwrite_refused'] and
         lab['test']['tool']==ref['rescue']['binding_tool_sha256'] and lab['guard']['overlays_only'],'binder')
    need(set(lab['guard']['refused'])=={'damaged','missing','incomplete','status4','status8'},'guard')
    for mode,why in lab['guard']['refused'].items():
        folder=jobs['guard',cpu]
        c=read(folder/(mode+'.json'))
        need(c['observed']==why and c['parent']==rescue and sha(folder/(mode+'.log'))==c['trace']
             and c['test_only'] and c['poweroff'] and not c['console'],'rescue negative '+mode)
    v={s:register(s,cpu) for s in steps}
    records[cpu]=v
    tasks.extend(jobs[s,cpu].name for s in steps)
    def folder(s):return jobs[s,cpu]/cpu
    for step,x in v.items():
        need(x['arch']==cpu and x['cms']==cp and x['physical_arm64']=='pending','candidate '+step)
        if step!='cms':need(x['index']==ip and x['rescue']==rescue and x['binding']==v['clean']['binding'],'binding '+step)
        for p in jobs[step,cpu].rglob('*.log'):
            raw=readlog(p)
            n=int(step=='back' and p==folder(step)/'fallback/boot.log')
            need(raw.count('HEALTH_FAILED')==raw.count('reboot: Restarting system')==n,'failure scope '+str(p))
    for s,p in [('picker','clean'),('revert','picker'),('back','picker'),('retry','back'),('disk','retry'),('files','retry'),('reject','clean'),('cut','clean')]:
        need(v[s]['parent']==jobs[p,cpu].name,'wrong parent '+s)
    x=v['cms']
    log=jobs['cms',cpu]/(cpu+'.serial.log')
    need(x['release_index']==ip and x['serial_sha256']==sha(log) and x['altered_index']==digest(idx+b'\n') and x['accepted'] and x['altered_refused'],'CMS')
    sequence(readlog(log),['CMS Verification successful','ZUNO_1319_R2_PRODUCTION_INDEX_VERIFIED '+cpu+' '+ip,cp,x['altered_index'],
          'CMS_verify:content verify error','ZUNO_1319_R2_ALTERED_INDEX_REFUSED '+cpu,'ZUNO_1319_R2_CONTENT_VERIFIED '+cpu+' signed','ZUNO_RC1_EXIT=0'])
    need(set(x['guest_checked'])=={a['path'] for a in doc['artifacts'] if a['arch'] in (cpu,'all')},'guest coverage')
    c,p,o,b,r,d,f,j,k=[v[s] for s in steps[1:]]
    need(c['fresh'] and c['desktop']=='1.3.10 A' and c['export_bytes']==9332326400 and c['fsck_passes']==[5,5],'blank install')
    sequence(readlog(folder('clean')/'install.log'),['RESCUE_PIN_VERIFIED arch='+cpu+' sha256='+ref['rescue']['signed_pin_sha256'],
             'M12_INSTALL_COMPLETE arch='+cpu,'BINDING_CREATED sha256='+c['binding'],c['binding']+'  installed.binding','FULL_EXPORT_MATCH','reboot: Power down'])
    need(all(x['bundle']==bundle for x in (p,b,r,j,k)) and all(x['manifest']==man for x in (p,b,r,k)) and j['approved_manifest']==man,'manifest')
    roots=dict(A=p['initial_A'],B=p['confirmed_B'])
    need(roots['B']['prefix_sha256']==ref['root_sha256'] and roots==dict(A=o['restored_A'],B=o['retained_B'])==b['original']==b['recovered']==r['roots']
         and d['root_B']==roots['B'] and f['root_A']==k['recovered_A']==roots['A'],'system root digests')
    need(o['picker_review_cancel'] and b['staged_stamp']==p['staged'] and b['picker_refusals']==2 and r['chain'][-len(b['chain']):]==b['chain'],'fallback parent')
    need(all(x['notes']==c['notes'] for x in (p,o,b,r,d,f,k)) and len(c['notes'])==2,'notes')
    need(d['refused']==3 and d['account_refused'] and d['unlocks']==['recovery','disk'] and d['state']['bytes']==6979321856 and
         d['state']['before_sha256']==d['state']['after_sha256'] and d['state']['allocated_overlay_bytes_in_partition']==0 and
         f['collision_refused'] and f['uid']==996 and f['mode']=='0600','encrypted state and files')
    denied=folder('disk')/'refused-1'
    raw=readlog(denied/'boot.log')
    sequence(raw,['GRUB_SELECT slot=B']+['No key available with this passphrase']*3+['M12_UNLOCK_FAILED_NO_DESKTOP'])
    need('LOGIN_ACTIVE' not in raw and not re.search(r'M12_BOOT_TRIAL slot=. try=[1-9]',raw)
         and read(denied/'encrypted-partition.json')==d['state'],'disk refusal')
    sequence(readlog(denied/'compare.log'),['PARTITION_before '+d['state']['before_sha256'],'PARTITION_after '+d['state']['after_sha256']])
    sequence(readlog(folder('disk')/'recovery/boot.log'),['M12_ENCRYPTED_STATE_UNLOCKED','GREETER_FRAME','AUTH_DENIED','LOGIN_ACTIVE'])
    for phase in ('export','restore'):
        path=folder('files')/(phase+'.log')
        t=readlog(path)
        need(sha(path)==f['logs'][phase] and all(t.count(h+'  '+name)==2 and t.count(name+': OK')==2
             for name,h in c['notes'].items()),'rescue file digests '+phase)
        if phase=='restore':sequence(t,['File exists','maple.txt: OK'])
    for stage,sub,order in [('clean','cold','A'),('picker','first-update','A'),('picker','first-update-B','B'),
            ('revert','restored','A'),('back','fallback','BA'),('back','cold-boot','A'),('retry','retry','A'),
            ('retry','retry-B','B'),('retry','ordinary-1','B'),('retry','ordinary-2','B'),('disk','recovery','B'),
            ('disk','ordinary','B'),('files','restored-files','A'),('cut','recovered','A'),
            ('picker','read-files','B'),('revert','files-A','A'),('back','files-A','A')]:
        ui=folder(stage)/sub
        t=readlog(ui/'boot.log')
        slot=order[-1]
        ver={'A':'1.3.10','B':'1.3.19'}[slot]
        need(''.join(re.findall('GRUB_SELECT slot=([AB])',t))==order and t.count('CONFIRM_MARKED slot=')==1,'boot order '+str(ui))
        seq=['HEALTH_FAILED slot=B version=1.3.19 reboot_for_bootloader_fallback=1','reboot: Restarting system'] if order=='BA' else []
        seq+=['GRUB_SELECT slot='+slot,'CONFIRM_MARKED slot='+slot,'HEALTHY slot='+slot+' version='+ver,'root_ro=1 builtin_verified=true','LOGIN_ACTIVE']
        if sub in ('first-update','retry'):
            seq+=['ZUNO_UPDATE_UI SUBMITTED','INSTALL_WORKER_BEGIN active=A bundle=managed-alpha-update.raucb',
                  'ZUNO_TRUST VERIFIED manifest_sha256='+man+' payload_verity=1','INSTALL_WORKER_COMPLETE verified_exit=0','ZUNO_UPDATE_UI READY']
            need(t.count('INSTALL_WORKER_BEGIN')==1 and 'update verified' in (ui/'ready.txt').read_text().lower(),'picker')
        if stage=='back' and sub!='files-A':seq+=['TRUST_REFUSED inactive_slot_untouched=1','ZUNO_UPDATE_UI REFUSED']
        sequence(t,seq+['reboot: Power down'])
        need(ver+' | slot '+slot in (ui/'system.txt').read_text(),'visible version '+str(ui))
        if sub in ('cold','files-A','read-files','ordinary-1','ordinary-2','recovery','ordinary','restored-files','recovered'):
            for filename,note in (('maple.txt','Silver clouds over water'),('willow.txt','Amber leaves in autumn')):
                need(digest(note.encode())==c['notes'][filename] and note in ' '.join((ui/filename).read_text().split()),'file '+str(ui))
        screens.append(dict(arch=cpu,phase=stage+'/'+sub,sequence=order,squashfs_helper_skipped=t.count('fsck.squashfs not found'),
                            boot_log=sha(ui/'boot.log'),display=sha(ui/'system.png')))
    for stage,sub in [('reject','reject'),('cut','cut')]:
        log=folder(stage)/sub/'instrument.log'
        strict_fsck(readlog(log),'C2ROOT')
        sequence(readlog(log),['ZUNO_RESCUE_FS VERIFIED device=/dev/vda3 passes=5','ZUNO_RESCUE_READY arch='+cpu,'STEP_RC=0','reboot: Power down'])
    path=folder('reject')/'reject/control.log'
    t=readlog(path)
    reasons=['cms-chain-signature-time-crl','architecture-domain-role','child-verification','unusable-clock','cms-chain-signature-time-crl']
    need(j['control']==sha(path) and list(j['refused'].values())==reasons and j['mode_0400_refused'] and
         j['inputs']['managed-alpha-update.raucb']==bundle and j['inputs']['wrong-arch.raucb']==assets[update(next(a for a in arches if a!=cpu))]
         and len(set(j['inputs'].values()))==4,'refusal cases')
    need(t.count('TRUST_REFUSED inactive_slot_untouched=1')==5 and 'INSTALL_WORKER_COMPLETE' not in t,'refusal')
    sequence(t,['GRUB_ORIGINAL_RESTORED']+['ZUNO_TRUST REFUSED '+reason for reason in reasons]+['ZUNO_TRUST REFUSED staged-file',
             'ZUNO_TRUST VERIFIED manifest_sha256='+man+' payload_verity=1','/dev/vda4: OK','/dev/vda5: OK','/boot-state/grub/grubenv: OK','reboot: Power down'])
    for filename in c['notes']:need(t.count('/state/zuno-user/'+filename+': OK')==2,'data readback')
    headroom[cpu]=int(re.search(r'/dev/mapper/zuno-state\s+\d+\s+\d+\s+(\d+)\s+\d+%\s+/state',t)[1])
    path=folder('cut')/'cut/control.log'
    t=readlog(path)
    sequence(t,['GRUB_ORIGINAL_RESTORED','OLD_BLOCKS','ZUNO_TRUST VERIFIED manifest_sha256='+man+' payload_verity=1',
                '50% Copying image to rootfs.1','CUT_BLOCKS',' A pending','ORDER=A B','PARTIAL_B_VERIFIED'])
    need(k['cut_log']==sha(path) and 'INSTALL_WORKER_COMPLETE' not in t and 'reboot: Power down' not in t and
         k['before'][0]!=k['after'][0] and k['after']==[k['target'][0],k['before'][1]] and k['after'][1]!=k['target'][1],'partial B')
    final=scratch/jobs['retry',cpu].name/cpu/'ordinary-2.qcow2'
    need(final.resolve()==final and stamp(final)==r['disk'] and not final.stat().st_mode & 0o222,'retry source')
    work.mkdir(exist_ok=True)
    need(hash_root(final,work,2**30,'A')==roots['A'] and hash_root(final,work,ref['root_bytes'],'B')==roots['B']
         and stamp(final)==r['disk'],'partition readback '+cpu)
    print('Reconciled 10 signed stages',cpu,flush=True)
# Preserve the adverse result even if an identical repeat reaches the planned cut.
failed=other/'slotrbcut-arm64-1'
failure=read(failed/'serial.json')
log=failed/'arm64/cut/control.log'
raw=log.read_text(errors='replace')
need(failure['status']==-2 and not failure['collisions'] and failure['samples']>0
     and 'KeyboardInterrupt' in (failed/'console.log').read_text()
     and not any(m in raw for m in ['ZUNO_TRUST VERIFIED','50% Copying','PARTIAL_B_VERIFIED','INSTALL_WORKER_COMPLETE']),
     'failure scope')
sequence(raw,['HEALTHY slot=A version=1.3.10','GRUB_ORIGINAL_RESTORED','managed-alpha-update.raucb: OK',
              'maple.txt: OK','willow.txt: OK',
              records['arm64']['picker']['initial_A']['partition_sha256']+'  /dev/vda4',
              'zuno-update[925]: ZUNO_M9 INSTALL_WORKER_BEGIN active=A','Memory cgroup out of memory: Killed process 925 (zuno-update)'])
incident=dict(attempt=failure,trace=retain(log),source='1.3.10 A',worker=925,planned_cut_reached=False,
              outcome='memory cgroup killed worker before verification marker, host wait interrupted',fixed=False)
failed_disk=scratch/failed.name/'arm64/cut.qcow2'
parent=scratch/jobs['clean','arm64'].name/'arm64/cold.qcow2'
need(failed_disk.resolve()==failed_disk and stamp(parent)==records['arm64']['clean']['disk'],'incident source')
st=stamp(failed_disk)
info=json.loads(subprocess.check_output(['qemu-img','info','--output=json',failed_disk]))
need(Path(info['full-backing-filename']).resolve()==parent and info['virtual-size']==9332326400,'incident parent')
control=readlog(jobs['reject','arm64']/'arm64/reject/control.log')
expected={slot:re.search(r'([0-9a-f]{64})  /dev/vda'+num,control)[1] for slot,num in [('A','4'),('B','5')]}
observed={slot:hash_root(failed_disk,work,2**30,slot)['partition_sha256'] for slot in ('A','B')}
need(stamp(failed_disk)==st and stamp(parent)==records['arm64']['clean']['disk'],'incident disk modified')
incident.update(expected=expected,observed=observed,stamp=st,parent=str(parent),same=expected==observed)
print('ARM64 worker incident, both system roots unchanged:',incident['same'])
for p in failed.rglob('*'):
    if p.is_file():retain(p)
queue.append(failure)
queue.sort(key=lambda m:m['start'])
gaps=[(datetime.fromisoformat(y['start'])-datetime.fromisoformat(x['end'])).total_seconds() for x,y in zip(queue,queue[1:])]
need(min(gaps)>=0 and len(set(tasks))==20,'serialized records')
excluded=[x.parent.name for x in other.glob('slotrb*/serial.json') if x.parent.name not in {p.name for p in jobs.values()}]
files={os.path.relpath(p,out):h for p,h in seen.items()}
write(out/'evidence.sha256',''.join(f'{h}  {n}\n' for n,h in sorted(files.items())))
write(out/'audit.json',dict(index=ip,cms=cp,assets=assets,inventory=inv,lists=lists,execution=queue,excluded=excluded,incident=incident,
                           min_gap_seconds=min(gaps),checks=records,desktop=screens,available_state_KiB=headroom))
tests=subprocess.run([sys.executable,'-B','-m','unittest','-v','test_release_readiness','test_f17_check_log'],
                     cwd=scripts,capture_output=True,text=True)
write(out/'test-results.txt',tests.stdout+tests.stderr)
passed_count=re.search(r'Ran (\d+) tests?',tests.stderr)
need(tests.returncode==0 and tests.stderr.strip().endswith('OK') and passed_count,'policy tests')
# Reviewer assessment of broader release gates. None is granted by a single subsystem review.
gates=[
 ('baseline','bounded','Encrypted A installs and repeated B boots on both targets.','Rehearse the frozen baseline with five consecutive cold boots per target including login, first input, file access and shutdown.'),
 ('accounts-session','bounded','Graphical login and shutdown after recovery.','Repeat session authorization, lock before suspend, wake, stale-session refusal, logout and crash cleanup.'),
 ('trust-updates','failed','Signed content and picker, tamper and trust refusals, fallback, retry and interruption verified.','Reproduce and resolve the starting updater memory kill. Review revocation coverage including a specifically revoked test signer, optional runtime identity, key lifecycle and boot trust.'),
 ('install-recovery','bounded','Blank installs, binding, fallback, recovery key and Personal restore.','Rehearse tester instructions and low-space update refusal and retry. Review state migration, wrong-target safety and remaining recovery boundaries.'),
 ('desktop-accessibility','bounded','Files previews, system identity and picker.','Bind keyboard-only navigation, scaling, accessibility, notifications, Files and Trash, multilingual input, hotplug and private diagnostic export to this candidate.'),
 ('resources-reliability','failed','ARM64 update worker killed by memory pressure. Earlier x86-64 panic remains unresolved.','CORE-01 requires a reviewed cause or mitigation. Agree budgets first, then repeat load, memory pressure, slot confirmation, suspend and soak tests.'),
 ('compatibility-scope','bounded','No optional pack qualification in this review.','Verify signed delivery and APP-14 isolation. Requalify Mousepad, Android Notepad and Windows 7-Zip on advertised targets, including persistence, upgrade, rollback, removal and reinstall.'),
 ('supply-chain','bounded','Signed inventory and media hashes checked.','Complete CORE-11 reproducibility, SEC-11 component inventory and patch ownership, SEC-13 license, provenance, source and redistribution review. Check for private material.'),
 ('operator-guidance','bounded','QEMU-only index and separate public signature.','Verify exact handoff, limits, checksums, recovery and redacted issue reporting. Assign owners and reviewers.'),
 ('physical-amd64','pending','Prior observations cannot qualify this image.','Approve a dedicated hardware build and safe disk. Qualify ThinkPad 3259T2Q install, rollback, recovery, graphics, input, USB, Wi-Fi, audio, sleep and persistence. Ethernet remains unclaimed.'),
 ('alpha-feedback','pending','Independent reports are unverified. Their availability is unknown.','Review representative Alpha use and repeated upgrade and recovery feedback, triage severity, retest and close release blockers.'),
 ('physical-arm64','pending','QEMU only.','Deferred by request. A specific board and hardware image are required for dual-hardware Beta.')]
candidate_id=rid+'@sha256:'+ip
rows=[dict(id=k,status=s,reviewed=v,remaining=n) for k,s,v,n in gates]
decisions={}
for track,cpus in checker.TRACKS.items():
    data=dict(schema=1,candidate_id=candidate_id,track=track,architectures=sorted(cpus),gates=rows)
    decision=checker.evaluate(data,out,track,candidate_id)
    need(decision['admission']=='blocked' and not decision['production_approval']
         and {r['gate'] for r in decision['blockers']}==checker.required(track),'admission')
    write(out/(track+'-checklist.json'),data)
    decisions[track]=decision
write(out/'admission.json',decisions)
labels=['Signed index accepted and altered copy refused','Blank encrypted install, recovery binding and A login',
        'Desktop picker update and signed B confirmation','Operator rollback and cold A access',
        'Failed B session, automatic A recovery and picker refusal','Retry from A, B confirmation and two ordinary B boots',
        'Disk refusals, recovery key, account challenge and ordinary unlock','Offline export, private restore and cold A access',
        'Five update refusals, staging permissions and positive control','Interrupted B write, intact A and both file previews']
matrix='\n'.join('| '+label+' | '+' | '.join(f'[Pass](../{jobs[s,cpu].name}/verified.json)' for cpu in arches)+' |' for s,label in zip(steps,labels,strict=True))
detail='\n'.join(f'| {k} | {s} | {v} | {n} |' for k,s,v,n in gates)
decision_rows='\n'.join(f"| [{name}]({name}-checklist.json) | {len(d['blockers'])} | {d['admission']} |" for name,d in decisions.items())
notes=records['amd64']['clean']['notes']
need(notes==records['arm64']['clean']['notes'],'cross-profile data')
skipped=sum(s['squashfs_helper_skipped'] for s in screens)
report=f"""# ZunoOS 1.3.19 R2 · CORE-06 acceptance review

{datetime.now().astimezone().isoformat(timespec='seconds')} · Managed Alpha · Private QEMU evidence

**Keep CORE-06 in progress for independent review. Hold Beta.** All 20 distinct signed-candidate scenarios succeeded across 21 attempts. The first ARM64 interruption attempt failed before the intended fault. A clean retry cannot clear that failure. This covers the specified virtual update and recovery workflows. It does not grant release approval or qualify hardware. Physical ARM64 remains pending.

## Open CORE-06 failure · ARM64

[First attempt](../slotrbcut-arm64-1/arm64/cut/control.log) · [Host log](../slotrbcut-arm64-1/console.log) · [Run record](../slotrbcut-arm64-1/serial.json)

The 3 GiB guest booted the original 1.3.10 A system, restored its boot configuration and checked the input file and both notes. At guest second 16.046, process 925 started the update worker. At 21.687 the kernel reported a memory cgroup kill of that same process. There was no trust-success marker, partial-write proof or planned stop. I ended the host wait after the failure, which explains the interrupt status. After the kill the review read the failed overlay without booting it. Full A and B hashes {'both matched' if incident['same'] else 'DID NOT BOTH MATCH'} the control from the same clean parent. The encrypted notes and boot environment on the failed overlay remain unverified. No monitored collision was reported.

The repository's updates-c1-r1 worker uses a 32 MiB soft threshold and a 64 MiB maximum. Those source settings are leads only. The effective limit, memory charges and cause on the signed 1.3.10 starting slot still need direct measurement. This failure cannot be attributed to the new B kernel. Reproduce on clean children, capture cgroup events, usage, staging and guest journal, then check both partition hashes, boot state and saved files after the kill. Qualify any fix on the affected starting image before promotion.

## Signed R2 scope

The review reconciled 16 prior guest checks and four new controls on fresh children of the matching clean R2 installations. Each cell links to its evidence receipt. Only the last two rows were newly exercised for this review. The earlier R1 controls do not count here.

| Workflow | x86-64 · q35 BIOS | ARM64 · virt UEFI |
|---|---|---|
{matrix}

Both guests started with 1.3.10 in A. B held 1.3.19 after the desktop update. Operator rollback and the injected first-boot fault used separate children. Each recovered to A. Retry used the recovered path with the test fault removed. The two successful ordinary B boots were separate cold starts. Review of {len(screens)} desktop sessions included boot selection, confirmation, health, login, recorded system-screen text and shutdown. Screenshot hashes are retained for manual review. This was not an independent visual accessibility review.

### Data and refusal evidence

* Three wrong disk entries per guest left the 6,979,321,856-byte encrypted partition unchanged. The recovery key unlocked storage and the greeter still rejected an incorrect account credential. Ordinary disk unlock also worked. Offline rescue restored both files from B to a separate A child with owner 996 and mode 0600. A conflicting destination was refused. Both previews matched after cold boot.
* maple.txt SHA-256 · {notes['maple.txt']}
* willow.txt SHA-256 · {notes['willow.txt']}
* Instrumented children refused a foreign signer, the other architecture's signed bundle, a damaged payload, an unusable clock and a stale revocation list. The staging check refused mode 0400 and accepted the valid control with mode 0600. Both system partitions, the GRUB environment and both notes retained their hashes. Stale-list refusal does not exercise an individually revoked signer.
* The interruption test paused RAUC at the 50% copy event and synced the guest. It verified new bytes near the start of B, old bytes near the end, A first in boot order and a pending receipt before stopping QEMU. The full A partition survived unchanged and Files reopened both notes. This bounded interruption does not simulate unsynced physical power failure or torn sectors.
* Available state storage during refusal was {headroom['amd64']:,} KiB on x86-64 and {headroom['arm64']:,} KiB on ARM64. Neither run exhausted space.

### Boot diagnostics and evidence limits

The normal boot logs contained {skipped} missing fsck.squashfs helper messages in the reviewed desktop sessions. Those boots skipped that helper on a read-only system root. The review separately read back all four A/B partitions from the final retry disks on Seagate. Each A matched its baseline, each B matched its recorded full hash and its payload bytes matched the signed inventory. This comparison does not make a skipped filesystem check a pass. Review the boot configuration before closing the warning.

The [earlier rescue review](../../managed-alpha-1316-index-r2/beta-review-2026-12-18/Beta-readiness.md) traced “File system check failed but did not detect errors” to a repair attempt on a read-only device. The checker returned 8 and rescue continued. It is retained separately. The R2 rescue evidence shows the clean five-pass C2ROOT check and dedicated engineering overlays refusing damaged metadata even with warning status zero, a missing checker, an incomplete check and exits 4 and 8. These are pre-signature engineering controls on matching media, outside the 20 guest checks. The same distinction applies to 30 successful binding trials per architecture. Each signed R2 clean install bound successfully once. Keep the intermittent R1 ARM64 binding incident and its original logs for review.

## Remaining release work

The release checker evaluated the following review judgments against the signed index. Counts describe open policy categories, not defects. A bounded category contains useful evidence but still lacks release-wide coverage. The unexpected memory kill and historical kernel panic remain open. The injected B session failure was deliberate.

| [Admission results](admission.json) | Open categories | Decision |
|---|---:|---|
{decision_rows}

| Gate | Status | Evidence and scope | Remaining action |
|---|---|---|---|
{detail}

**Next within CORE-06.** Resolve the worker failure first. Have an independent reviewer check the signed chain, low-space behavior, revocation coverage with isolated test credentials, and QA-04 and SEC-13 dependencies. Agree acceptance budgets and retain the original failures. No production revocation or key change was attempted. The separate x86-64 Beta track requires hardware qualification and independent Alpha feedback. Physical ARM64 applies to the dual-hardware track.

## Evidence integrity

* Index SHA-256 · {ip}
* Detached CMS SHA-256 · {cp}
* Public enrollment SHA-256 · {enrollment}
* [Audit](audit.json) contains the eight indexed assets, source inventory, recorded partition digests, file checks, and guest references. The host verified the CMS and reread all eight assets. R2 retains R1 update bundles and replaces both rescue images. The prior signature was refused for the new index.
* [Retained evidence hashes](evidence.sha256) cover {len(files)} distinct files. Replayed {len(lists)} checksum lists with {sum(x['entries'] for x in lists)} entries. [Policy tests](test-results.txt) passed {passed_count[1]} tests.
* {len(queue)} contributing queue records, including preparation, the failed attempt and reviews, had zero reported collisions. Minimum gap between records was {min(gaps):g} seconds. The queue samples monitored processes, so the record describes detected overlap only. The current review runs under the same lock. Its [completion record](serial.json) is written on exit. Prior excluded runs are listed in the audit. No publication, deployment or hardware test.
"""
write(out/'Verified-results.md',report)
sources=['core06_lab.py','f18_slotreject.py','f18_slotcut.py','f18_slotrbaccept.py','roadmap_progress.py','f18_queue.py','release_readiness.py']
write(out/'tools.json',{p:sha(scripts/p) for p in sources})
write(out/'verified.json',dict(index=ip,cms=cp,tasks=tasks,decision='blocked pending updater investigation and independent review',
      physical_arm64='pending',evidence=sha(out/'evidence.sha256'),audit=sha(out/'audit.json'),
      report=sha(out/'Verified-results.md'),admission=sha(out/'admission.json')))
summed={p.name:sha(p) for p in sorted(out.iterdir()) if p.is_file() and p.name!='console.log'}
write(out/'SHA256SUMS',''.join(f'{h}  {n}\n' for n,h in summed.items()))
for line in (out/'SHA256SUMS').read_text().splitlines():
    h,name=line.split('  ',1)
    need(h==summed[name]==sha(out/name),'review readback '+name)
print('Rechecked',len(summed),'outputs. CORE-06 review saved. Acceptance and Beta blocked.')
