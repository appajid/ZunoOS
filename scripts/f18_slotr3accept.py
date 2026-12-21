"""Consolidate signed R3 evidence under the disk queue. This never promotes a release."""
from core06_r3_index import *
import release_readiness as checker
from datetime import datetime as timestamp
from collections import Counter

need(arch=='both' and task.startswith('slotr3accept-'),'joint R3 review')
sig,cpin=authenticate_r3()
ip,idx=ipin,blob
doc=json.loads(idx,object_pairs_hook=verify['parse_object'])
need((doc['candidate'],doc['version'],doc['channel'],doc['track'],doc['enrollment_sha256'])==
     (cid,'1.3.19','managed-alpha','qemu-alpha',enrollment),'release identity')
assets={a['path']:a['sha256'] for a in doc['artifacts']}
inv=read(r3/'inventory/source-inventory.json')
need(assets['inventory/source-inventory.json']==doc['source_inventory_sha256'] and
     all(assets[update(c)]==refs[c]['update']['bundle_sha256'] and
         assets[media(c)]!=refs[c]['rescue']['sealed_installer_sha256'] for c in arches),'R2 to R3 delta')
seen={}
lists=[]
def retain(path):
    path=path.resolve()
    need((path.is_relative_to(other) or path in {index_path,r3/'SHA256SUMS',r3/'inventory/source-inventory.json'})
         and path.is_file() and path.stat().st_size<64*2**20,'evidence '+str(path))
    h=sha(path)
    need(seen.setdefault(path,h)==h,'changed '+str(path))
    return h
steps=('cms','clean','picker','revert','back','retry','disk','files','reject','cut')
jobs={}
queue=[]
def register(step,cpu):
    p=good('slotr3'+('live' if step in steps[1:] else '')+step,cpu)
    jobs[step,cpu]=p
    meta=read(p/'serial.json')
    need(meta['task']==p.name and meta['samples']>0 and meta['status']==0 and not meta['collisions'],'monitor')
    queue.append(meta)
    for f in p.rglob('*'):
        if f.is_file():retain(f)
    return read(p/'verified.json')
for step in ('cmsaudit','livesummary','liveauto','liveretryaudit','liverestoreaudit','livecontrolaudit'):
    ref=register(step,'both')
    folder=jobs[step,'both']
    need(ref['index']==ip and ref['cms']==cpin and ref['candidate']==cid and not ref['release']
         and retain(folder/'Verified-results.md')==ref['report'],'review '+step)
    if 'audit' in ref:need(retain(folder/'audit.json')==ref['audit'],'audit '+step)
    file=folder/('SHA256SUMS' if 'checksums' in ref else 'evidence.sha256')
    actual=retain(file)
    need(actual==ref.get('checksums',ref.get('evidence',actual)),'prior list '+step)
    rows=file.read_text().splitlines()
    need(len(rows)==ref.get('checked',len(rows)) and rows,'list size')
    for line in rows:
        h,name=line.split('  ',1)
        need(retain(folder/name)==h,'checksum '+name)
    lists.append(dict(file=str(file.relative_to(other)),sha256=actual,entries=len(rows)))
    print('Replayed',step,len(rows),'entries')
replay=register('replay','both')
need(replay['index']==ipin and replay['prior_cms']==cp and replay['original_accepted'] and replay['old_signature_refused'],'index replay')
inspections=[]
warnings=[]
rescues=[]
memory={}
def readlog(p):
    raw=p.read_text(errors='replace').replace('\r','')
    need(not re.search(r'File system check failed|fsck exited|Kernel panic|Oops:|I/O error|EXT4-fs error|SQUASHFS error|oom-kill|Memory cgroup out of memory|Out of memory: Killed process|worker query timed out|ZUNO_RESCUE_FS REFUSED',raw),'log '+str(p))
    return raw
def sequence(log,markers):
    pos=0
    for marker in markers:
        need(marker in log[pos:],'expected '+marker+' in '+str(cpu))
        pos=log.index(marker,pos)+len(marker)
tasks=[]
records={}
headroom={}
screens=[]
for cpu in ('arm64','amd64'):
    ref=inv['architectures'][cpu]
    rescue=assets[media(cpu)]
    bundle=assets[update(cpu)]
    man=ref['update']['manifest_sha256']
    need(ref['rescue']['sealed_installer_sha256']==rescue and ref['update']['bundle_sha256']==bundle,'media identities')
    z=register('rootcheck',cpu)
    zi=jobs['rootcheck',cpu]
    inspections.append(zi.name)
    need(z['arch']==cpu and z['cms']==cpin and z['index']==ip and not z['helper_present']
         and sha(zi/'inspection.log')==z['inspection'],'root inspection')
    mem=register('memory',cpu)
    need(mem['rescue']==rescue and mem['bundle']==bundle and mem['kills']==0 and mem['max_events']==0
         and mem['limits']==['33554432','67108864'] and mem['peak']<67108864,'engineering probe')
    memory[cpu]={k:mem[k] for k in ('peak','samples','high_events','kills','limits')}
    v={s:register(s,cpu) for s in steps}
    records[cpu]=v
    tasks.extend(jobs[s,cpu].name for s in steps)
    def folder(s):return jobs[s,cpu]/cpu
    for step,x in v.items():
        need(x['arch']==cpu and x['cms']==cpin and x['index']==ip and x['candidate']==cid and
             x['physical_arm64']=='pending' and not x['release'],'candidate '+step)
        if step!='cms':
            need(x['rescue']==rescue and x['signature']==ref['rescue']['cms_sha256'] and
                 x['update_sha256']==bundle and x['binding']==v['clean']['binding'],'binding '+step)
            need(x['transcripts']=={str(p.relative_to(jobs[step,cpu])):retain(p) for p in folder(step).rglob('*.log')},'logs '+step)
        for p in jobs[step,cpu].rglob('*.log'):
            raw=readlog(p)
            n=int(step=='back' and p==folder(step)/'fallback/boot.log')
            need(raw.count('HEALTH_FAILED')==raw.count('reboot: Restarting system')==n,'failure scope '+str(p))
            if 'ZUNO_RESCUE_FS VERIFIED' in raw:
                strict_fsck(raw,'C2ROOT')
                need(raw.count('ZUNO_RESCUE_FS VERIFIED device=/dev/vda3 passes=5')==1,'rescue check')
                rescues.append(str(p.relative_to(other)))
            skipped=re.findall(r'fsck: fsck.squashfs not found; ignore /dev/vda([45])',raw)
            selections=re.findall(r'GRUB_SELECT slot=([AB])',raw)
            need(len(skipped)==raw.count('fsck.squashfs not found') and
                 skipped==[{'A':'4','B':'5'}[s] for s in selections],'warning attribution '+str(p))
            for slot in selections:warnings.append(dict(arch=cpu,path=str(p.relative_to(other)),slot=slot))
    for s,p in [('picker','clean'),('revert','picker'),('back','picker'),('retry','back'),('disk','retry'),('files','retry'),('reject','clean'),('cut','clean')]:
        need(v[s]['parent']==jobs[p,cpu].name,'wrong parent '+s)
    x=v['cms']
    log=jobs['cms',cpu]/(cpu+'.serial.log')
    need(x['release_index']==ip and x['serial_sha256']==sha(log) and x['altered_index']==digest(idx+b'\n') and x['accepted'] and x['altered_refused'],'CMS')
    sequence(readlog(log),['CMS Verification successful','ZUNO_1319_R3_PRODUCTION_INDEX_VERIFIED '+cpu+' '+ip,cpin,x['altered_index'],
          'CMS_verify:content verify error','ZUNO_1319_R3_ALTERED_INDEX_REFUSED '+cpu,'ZUNO_1319_R3_CONTENT_VERIFIED '+cpu+' signed','ZUNO_RC1_EXIT=0'])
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
    need(roots==z['roots'] and z['parent']==jobs['retry',cpu].name and stable(final)==r['disk'],'inspected root pair')
    need(j['expected_notes']==c['notes'] and k['recovered_B_unchanged'] and k['partial_B']['prefix_sha256']
         not in {k['initial_B']['prefix_sha256'],ref['root_sha256']},'interruption evidence')
    monitor=jobs['memory',cpu]
    samples=[list(map(int,l.split()[1:])) for l in readlog(monitor/cpu/'baseline/control.log').splitlines()
             if re.fullmatch(r'MEM( \d+){10}',l)]
    need(len(samples)==mem['samples'] and max(s[1] for s in samples)==mem['peak']
         and list(map(max,zip(*samples)))[-3:]==[mem['high_events'],0,0] and
         read(monitor/'worker.json')['updater']==read(good('slotr3seal',cpu)/'verified.json')['worker'],'worker data')
    print('Reconciled 10 signed steps',cpu)
incident=other/'slotrbcut-arm64-1/arm64/cut/control.log'
need('Memory cgroup out of memory: Killed process 925 (zuno-update)' in incident.read_text(errors='replace'),'R2 incident')
retain(incident)
excluded=[]
for path in sorted(other.glob('slotr3*/serial.json')):
    if not re.fullmatch(r'slotr3(live\w+|cms\w*|rootcheck|accept)-(arm64|amd64|both)-\d+',path.parent.name):continue
    item=read(path)
    if item['task'] in {x['task'] for x in queue}:continue
    need(item['status'] or item['collisions'],'unreviewed success '+item['task'])
    retain(path)
    retain(path.parent/'console.log')
    excluded.append(item)
queue.sort(key=lambda m:m['start'])
combined=sorted(queue+excluded,key=lambda m:m['start'])
gaps=[(timestamp.fromisoformat(y['start'])-timestamp.fromisoformat(x['end'])).total_seconds()
      for x,y in zip(combined,combined[1:])]
need(min(gaps)>=0 and len(set(tasks))==20,'queue chronology')
print('Signed workflow and failure scope reconciled')
tests=subprocess.run([sys.executable,'-B','-m','unittest','-v','test_release_readiness','test_f17_check_log'],
                     cwd=scripts,capture_output=True,text=True)
write(out/'test-results.txt',tests.stdout+tests.stderr)
passed_count=re.search(r'Ran (\d+) tests?',tests.stderr)
need(tests.returncode==0 and tests.stderr.strip().endswith('OK') and passed_count,'policy tests')
# Reviewer assessment of broader release gates. None is granted by a single subsystem review.
gates=[
 ('baseline','bounded','Encrypted A installs and repeated B boots on both targets.','Rehearse the frozen baseline with five consecutive cold boots per target including login, first input, file access and shutdown.'),
 ('accounts-session','bounded','Graphical login and shutdown after recovery.','Repeat session authorization, lock before suspend, wake, stale-session refusal, logout and crash cleanup.'),
 ('trust-updates','bounded','Signed content and picker, tamper and trust refusals, fallback, retry and interruption verified.','Review R3 memory evidence, the skipped root check and low-space handling. Review revocation coverage including a specifically revoked test signer, optional runtime identity, key lifecycle and boot trust.'),
 ('install-recovery','bounded','Blank installs, binding, fallback, recovery key and Personal restore.','Rehearse tester instructions and low-space update refusal and retry. Review state migration, wrong-target safety and remaining recovery boundaries.'),
 ('desktop-accessibility','bounded','Files previews, system identity and picker.','Bind keyboard-only navigation, scaling, accessibility, notifications, Files and Trash, multilingual input, hotplug and private diagnostic export to this candidate.'),
 ('resources-reliability','failed','R3 memory probe stayed below the hard limit. The earlier x86-64 panic remains unresolved.','CORE-01 requires a reviewed cause or mitigation. Agree budgets first, then repeat load, memory pressure, slot confirmation, suspend and soak tests.'),
 ('compatibility-scope','bounded','No optional pack qualification in this review.','Verify signed delivery and APP-14 isolation. Requalify Mousepad, Android Notepad and Windows 7-Zip on advertised targets, including persistence, upgrade, rollback, removal and reinstall.'),
 ('supply-chain','bounded','Signed inventory and media hashes checked.','Complete CORE-11 reproducibility, SEC-11 component inventory and patch ownership, SEC-13 license, provenance, source and redistribution review. Check for private material.'),
 ('operator-guidance','bounded','QEMU-only index and separate public signature.','Verify exact handoff, limits, checksums, recovery and redacted issue reporting. Assign owners and reviewers.'),
 ('physical-amd64','pending','Prior observations cannot qualify this image.','Approve a dedicated hardware build and safe disk. Qualify ThinkPad 3259T2Q install, rollback, recovery, graphics, input, USB, Wi-Fi, audio, sleep and persistence. Ethernet remains unclaimed.'),
 ('alpha-feedback','pending','Independent reports are unverified. Their availability is unknown.','Review representative Alpha use and repeated upgrade and recovery feedback, triage severity, retest and close release blockers.'),
 ('physical-arm64','pending','QEMU only.','Deferred by request. A specific board and hardware image are required for dual-hardware Beta.')]
candidate_id=cid+'@sha256:'+ip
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
need(len(assets)==len(doc['artifacts'])==8 and set(verify['MEDIA'])<=set(assets),'coverage')
projection=dict(assets,**{'release-index.json':ip})
need((r3/'SHA256SUMS').read_text()==''.join(f'{projection[k]}  {k}\n' for k in sorted(projection)),'checksum projection')
for a in doc['artifacts']:
    p=r3/a['path']
    need(p.resolve()==p and p.is_relative_to(r3) and '..' not in p.parts and not p.stat().st_mode&0o222,'read-only asset')
    s=stamp(p)
    need(s[2]==a['bytes'] and sha(p)==a['sha256'] and stamp(p)==s,'asset '+a['path'])
    print('Verified',a['path'])

need(frozen_r3()==(frozen,pins) and authenticate_r3()==(sig,cpin),'signed package unchanged')
for cpu in arches:
    folder=jobs['rootcheck',cpu]
    for slot in 'AB':
        excerpt=(folder/('checkfs-'+slot+'.txt')).read_text()
        sequence(excerpt,['fsck $spinner','-t "$TYPE" "$DEV"','FSCKCODE=$?', 'FSCKCODE & 4','return 1',
                          '"$FSCKCODE" -gt 1','File system check failed but did not detect errors','return 0'])
    need(retain(folder/'inspection.log')==read(folder/'verified.json')['inspection'],'readback')
counts=Counter((m['arch'],m['slot']) for m in warnings)
need(all(counts[cpu,slot] for cpu in arches for slot in 'AB'),'warning coverage')
files={os.path.relpath(p,out):h for p,h in seen.items()}
write(out/'evidence.sha256',''.join(f'{h}  {n}\n' for n,h in sorted(files.items())))
write(out/'audit.json',dict(candidate=cid,index=ipin,cms=cpin,enrollment=enrollment,assets=assets,inventory=inv,
    lists=lists,checks=records,execution=queue,excluded=excluded,inspections=inspections,engineering_memory=memory,
    skipped=warnings,rescue_checks=rescues,screens=screens,available_state_KiB=headroom,release=False,physical_arm64='pending'))
labels={'amd64':'x86-64','arm64':'ARM64'}
warning_rows='\n'.join(f"| {labels[cpu]} | {counts[cpu,'A']} | {counts[cpu,'B']} | [Boot log and hashes](../{jobs['rootcheck',cpu].name}/inspection.log) · [A function](../{jobs['rootcheck',cpu].name}/checkfs-A.txt) · [B function](../{jobs['rootcheck',cpu].name}/checkfs-B.txt) |" for cpu in arches)
decision_rows='\n'.join(f"| [{track}]({track}-checklist.json) | {len(d['blockers'])} | {d['admission']} |" for track,d in decisions.items())
detail='\n'.join(f'| {k} | {s} | {why} | {next_step} |' for k,s,why,next_step in gates)
memory_rows='\n'.join(f"| {labels[cpu]} | {m['peak']/2**20:.2f} MiB | {m['samples']} | {m['high_events']} | {m['kills']} |" for cpu,m in memory.items())
excluded_rows='\n'.join(f"- [{x['task']}](../{x['task']}/console.log) · status {x['status']}, {len(x['collisions'])} recorded overlaps." for x in excluded)
report=f"""# ZunoOS 1.3.19 R3 · CORE-06 acceptance review

**20 of 20 signed QEMU workflow checks verified. Formal CORE-06 acceptance remains open. Beta is blocked.**

The review covers the Managed Alpha R3 installers with the repaired 1.3.10 starting slot A and signed 1.3.19 update to B. It reconciles earlier QEMU runs with the signed release and newly reads back all four installed root partitions. The two offline inspections used a Linux analysis VM with disposable overlays on Seagate. They are separate from the guest boot results. No release image, key or physical device changed.

## Evidence by profile

| Check | x86-64 QEMU | ARM64 QEMU |
|---|---|---|
{matrix}

Both profiles saved and recovered maple.txt and willow.txt. The injected B failure was intentional. The retry completed and each profile subsequently booted B twice. During the interruption test the writer paused at the 50% progress message and the guest synced before the VM was stopped. B was incomplete and A stayed intact. This does not cover a physical power cut with outstanding writes. Offline restoration used a command line and synthetic data.

## Why the SquashFS warning appears

There were {len(warnings)} skipped checks in the accepted workflow logs, including control boots, the deliberate failed boot and the refusal tests. A fallback log can cover two boot attempts. The count is separate from the number of workflow checks.

| Profile | Slot A, vda4 | Slot B, vda5 | Installed initramfs evidence |
|---|---:|---:|---|
{warning_rows}

The installed initramfs script scripts/local dispatches checkfs before mounting the root. Its scripts/functions invokes fsck with the filesystem type. The logs show util-linux trying to dispatch to fsck.squashfs. Both slots are read-only SquashFS. Each initramfs contains the generic fsck tool but lacks that helper. The utility reports that it ignored the device. This is a skipped check. The log alone establishes neither corruption nor integrity. The separate offline readbacks matched the complete A and B partitions from the successful retry, including A against the installer reference and the B payload against the signed inventory. They establish the sampled disk contents, not a guarantee of verification on every boot.

The normal root function returns failure for status bit 4 but can warn and return success for other nonzero errors, including 8. This is source behavior. The inspection did not inject that status. The earlier “File system check failed but did not detect errors” incident concerned read-only ext4 rescue. It remains in the earlier record. No such runtime message was accepted in these R3 workflows. The separate C2ROOT checks on vda3 showed all five e2fsck passes in {len(rescues)} rescue logs. The Linux analysis VM's own startup messages concern its builder root and are excluded from guest counts.

**Decision** · Do not count the missing helper as a passed integrity gate. Before closing the warning, define an explicit validation path for immutable roots. Verify the selected slot against authenticated contents before use, or demonstrate an equivalent existing enforcement path. Limit any fsck exemption to identified read-only SquashFS slots. Keep writable filesystems and rescue checks separate. Test valid, corrupted, wrong-slot and missing-verifier cases on disposable copies with refusal or safe fallback. Do not simply suppress output or install a helper that always succeeds. Any changed boot image requires a new signed candidate.

## Earlier ARM64 updater failure

The [original R2 worker kill](../slotrbcut-arm64-1/arm64/cut/control.log) remains recorded. R3 reached the intentional interruption on both targets. No matching memory kill occurred in the reviewed R3 workflow logs. Earlier engineering probes used the same R3 installer hashes and identical 1.3.19 update bundles before the R3 index was signed. They are supporting observations outside the 20 checks.

| Profile | Sampled worker peak | Samples | Soft threshold events | OOM kills |
|---|---:|---:|---:|---:|
{memory_rows}

The 3 GiB guests used 32 MiB soft and 64 MiB hard worker limits. Samples include charged cache and can miss instantaneous peaks. Both showed reclaim activity and zero hard-limit hits. This addresses the observed failure for this workflow. It does not qualify sustained pressure or close CORE-01. The refusal runs had {headroom['amd64']:,} KiB available on x86-64 and {headroom['arm64']:,} KiB on ARM64. Low-space refusal and retry remain unverified here.

## What still blocks release

The exact candidate has strong evidence for the CORE-06 verification row. Acceptance also requires the roadmap's definition of done. Complete boot integrity and low-space work, test a genuinely revoked signer with isolated credentials, review key lifecycle and optional-pack trust, record the source revision, predeclared budgets and supported profiles, and obtain independent QA-04 and SEC-13 review. The stale revocation-list test and untrusted chain test do not establish refusal of a specifically revoked certificate.

**Next priorities** · Resolve the earlier x86-64 kernel panic under CORE-01 with an independently reviewed cause or mitigation. Close the remaining CORE-06 controls on a qualified build, then rerun candidate-specific managed Alpha checks before hardware admission. This QEMU package must stay off physical disks. Physical ARM64 remains pending and is a separate decision from x86-64 Beta.

The release checker evaluated conservative review judgments against this exact index. A bounded category has partial coverage. Counts are open policy categories, not the number of independent bugs. No candidate-specific independent Alpha feedback has been verified here. Whether reports exist elsewhere is unknown.

| Admission track | Open categories | Result |
|---|---:|---|
{decision_rows}

| Gate | Status | Evidence | Remaining work |
|---|---|---|---|
{detail}

## Audit trail

- Index SHA-256 · {ipin}
- CMS SHA-256 · {cpin}
- Public enrollment SHA-256 · {enrollment}
- Verified the CMS and all eight indexed files. Replayed {len(lists)} prior evidence lists with {sum(l['entries'] for l in lists)} entries. [Audit JSON](audit.json) contains exact hashes, trial records, boot evidence, exclusions and scope.
- [Evidence list](evidence.sha256) covers {len(files)} distinct files. [Admission decisions](admission.json) · [Policy and log tests](test-results.txt) · {passed_count[1]} tests passed.
- {len(queue)} contributing queue records with no observed overlap. Minimum gap across reviewed intervals including exclusions was {min(gaps):g} seconds. The [review completion record](serial.json) is written on exit. Monitoring is sampled.
- The first ARM64 root inspection printed an error string from source. The log checker rejected it. The repeat transported source separately and preserved runtime error checks. Earlier rejected trials include a worker-start assertion error and an audit timestamp parsing error. None earned credit.

### Excluded attempts
{excluded_rows}

Private engineering review only. No publishing, deployment, hardware testing or production approval.
"""
write(out/'Verified-results.md',report)
write(out/'verified.json',dict(index=ipin,cms=cpin,candidate=cid,tasks=tasks,inspections=inspections,
      decision='pending independent review and remaining controls',beta='blocked',skipped=len(warnings),release=False,
      physical_arm64='pending',evidence=sha(out/'evidence.sha256'),audit=sha(out/'audit.json'),
      report=sha(out/'Verified-results.md'),admission=sha(out/'admission.json')))
sums={p.name:sha(p) for p in sorted(out.iterdir()) if p.is_file() and p.name!='console.log'}
write(out/'SHA256SUMS',''.join(f'{h}  {n}\n' for n,h in sums.items()))
for manifest in ('evidence.sha256','SHA256SUMS'):
    for line in (out/manifest).read_text().splitlines():
        need(sha(out/line[66:])==line[:64],'readback '+line[66:])
print('Verified 20 signed checks, reviewed',len(warnings),'skips. Independent acceptance pending. Beta blocked.')
