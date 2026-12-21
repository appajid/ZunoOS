"""Refresh the proposal's live section from completed, isolated task receipts.
Run after each stage. Preserve every checklist decision outside the generated block.
"""
import argparse,hashlib,json,os,re,tempfile
from collections import Counter
from pathlib import Path
repo=Path(__file__).resolve().parent.parent
road=repo/'docs/ZunoOS_Implementation_Roadmap.md'
base=Path('/Volumes/Macintosh HD2/ZunoOS/build/slot-confirmation-1319-r1')
start='<!-- BEGIN ZUNOOS 1319 PROGRESS -->'
end='<!-- END ZUNOOS 1319 PROGRESS -->'
stages=[
    ('slotbuild','Build and verify partitions',False),
    ('slotboot','Preview boots, load and fallback',False),
    ('slotkit','Offline signing kit',True),
    ('slotsign','Enrolled signatures and signed bundles',True),
    ('slotupdate','Signed desktop update from B to A',False),
    ('slotlive','Signed boot, cold boot, load and automatic fallback',False),
    ('slotrestore','Operator rollback and picker check',False),
    ('slotrecord','Consolidated evidence review',True),
]
remaining=[
 ('slotfreeze','Freeze package and record source hashes',True),
 ('slotcheck','Independent package and installer filesystem checks',False),
 ('slotindex','Offline release-index kit and refusal tests',True),
 ('slotblank','Blank encrypted install with test files',False),
 ('slotreject','Wrong signer, architecture, corruption and trust policy',False),
 ('slotcut','Interrupted update and saved data recovery',False),
 ('slotfirst','First signed update from A and confirmed B',False),
 ('slotback','Failed first B boot and automatic recovery to A',False),
 ('slotretry','Desktop retry and two ordinary B boots',False),
 ('slotoffline','Offline file restore and recovery unlock',False),
 ('slotcms','Owner-signed index and altered-index refusal',False),
]
rebuild=[
    ('stage','Authenticate R1, stage both media sets',True),
    ('make','Rebuild rescue with the tested binding tool',False),
    ('boot','Cold boot and verify template and signature',False),
    ('test','Repeat binding and test invalid inputs',False),
    ('guard','Refuse damaged, missing and incomplete checks and errors',False),
    ('install','Provision a blank disk and boot the exported desktop',False),
    ('freeze','Freeze the R2 manifest and checksums',True),
    ('check','Read back the R2 package and check both filesystems',False),
    ('kit','Validate the offline signing kit and refusal cases',True),
    ('report','Review serialized logs and evidence hashes',True),
]
def receipt(stage,cpu):
    valid=[]
    for p in base.glob(f'{stage}-{cpu}-*/serial.json'):
        doc=json.loads(p.read_bytes())
        if doc['task']!=p.parent.name or doc['status'] or doc['samples']<=0 or doc['collisions']:continue
        file=p.parent/({'slotfreeze':'pending.json','slotindex':'receipt.json'}[stage] if stage in ('slotfreeze','slotindex') else 'Verified-results.md' if stage in ('slotkit','slotrecord') else 'verified.json')
        if file.is_file() and file.stat().st_size:valid.append((doc['end'],file))
    return max(valid,default=None)
def render(text):
    if not base.parents[2].is_mount() or not base.is_dir() or base.resolve()!=base:raise ValueError('Expected HD2 evidence')
    items=re.findall(r'^- \[([ xX])\] \*\*([A-Z0-9]+-\d+) — .*?\*\* · \*\*(P\d)\*\*',text,re.M)
    checks=re.findall(r'^[ \t]*- \[([ xX])\]',text,re.M)
    total=Counter(k for _,_,k in items)
    done=Counter(k for x,_,k in items if x!=' ')
    if len(items)!=len({i for _,i,_ in items}) or 'CORE-06' not in {i for _,i,_ in items}:raise ValueError('Task IDs')
    completed=0
    rows=[]
    times=[]
    for stage,label,shared in stages+remaining:
        slots=[]
        for cpu in ('amd64','arm64'):
            entry=receipt(stage,'both' if shared else cpu)
            if entry:
                times.append(entry[0])
                slots.append('[Pass]('+entry[1].as_uri()+')')
            else:slots.append('Pending')
        completed+=int('Pending' not in slots)
        rows.append('| '+label+' | '+' | '.join(slots)+' |')
    if not times:raise ValueError('No receipts')
    follow=completed-sum(row.count('[Pass]')==2 for row in rows[:len(stages)])
    completed-=follow
    rebuild_rows=[]
    n=0
    for step,label,shared in rebuild:
        entries=[receipt('slotrb'+step,'both' if shared else cpu) for cpu in ('amd64','arm64')]
        times.extend(x[0] for x in entries if x)
        n+=int(all(entries))
        rebuild_rows.append('| '+label+' | '+' | '.join('[Pass]('+x[1].as_uri()+')' if x else 'Pending' for x in entries)+' |')
    links=[]
    ready=receipt('slotrbkit','both')
    if ready:
        packet=json.loads(ready[1].read_bytes())
        links.append('[Offline signing instructions]('+(Path(packet['path'])/'Instructions.txt').as_uri()+')')
    evidence=receipt('slotrbreport','both')
    if evidence:links.append('[R2 test report]('+evidence[1].with_name('Verified-results.md').as_uri()+')')
    control=receipt('slotrbreplay','both')
    if control:
        times.append(control[0])
        links.append('[R1 signature refused on R2 · host control]('+control[1].as_uri()+')')
    signed=[]
    for cpu,label in [('amd64','x86-64'),('arm64','ARM64')]:
        item=receipt('slotrbcms',cpu)
        if not item:continue
        status_doc=json.loads(item[1].read_bytes())
        if not ready or status_doc['release_index']!=packet['index'] or not (status_doc['accepted'] and status_doc['altered_refused']):
            raise ValueError('R2 CMS evidence')
        signed.append(status_doc['cms'])
        times.append(item[0])
        links.append('[R2 signature and tamper test · '+label+']('+item[1].as_uri()+')')
    if len(set(signed))>1:raise ValueError('Mismatched R2 signatures')
    signed_report=base/'Rescue-1.3.19-R2/Signed-index-verification/Verified-results.md'
    if len(signed)==2 and signed_report.is_file():
        body=signed_report.read_text()
        if signed[0] in body and packet['index'] in body:
            links.append('[R2 signed-index verification report]('+signed_report.as_uri()+')')
    signing_status=['Owner signature and guest verification pending.','One guest verified the signature and refused an altered index.','Both guests verified the signature and refused an altered index.'][len(signed)]
    if links:rebuild_rows+=['',' · '.join(links)]
    rehearsal=[
        ('clean','Blank install, recovery binding and cold boot on A'),
        ('picker','Desktop picker, signed 1.3.19 on B and saved files'),
        ('revert','Operator rollback to A, partition checks and saved files'),
    ]
    verified={}
    for step,label in rehearsal:
        cells=[]
        for cpu in ('amd64','arm64'):
            item=receipt('slotrb'+step,cpu)
            if not item:
                cells.append('Pending')
                continue
            record=json.loads(item[1].read_bytes())
            if (len(signed)!=2 or record['arch']!=cpu or record['index']!=packet['index']
                    or record['cms']!=signed[0] or not record['binding']):
                raise ValueError('R2 rehearsal identity')
            if step!='clean':
                parent=verified[('clean' if step=='picker' else 'picker',cpu)]
                if record['parent']!=parent[0] or record['binding']!=parent[1]:
                    raise ValueError('R2 rehearsal lineage')
            verified[step,cpu]=item[1].parent.name,record['binding']
            times.append(item[0])
            cells.append('[Pass]('+item[1].as_uri()+')')
        if step=='clean':
            rebuild_rows+=['', '| Signed R2 clean-install rehearsal | x86-64 | ARM64 |','|---|---|---|']
        rebuild_rows.append('| '+label+' | '+' | '.join(cells)+' |')
    summary=base/'Rescue-1.3.19-R2/Clean-install/Verified-results.md'
    if len(verified)==6 and summary.is_file() and all(x[0] in summary.read_text() for x in verified.values()):
        rebuild_rows+=['','[Signed R2 clean-install report]('+summary.as_uri()+')']
    recovery={}
    rebuild_rows+=['','| Signed R2 automatic recovery | x86-64 | ARM64 |','|---|---|---|']
    for step,label in [('back','Failed B boot, automatic A recovery and saved files'),
                       ('retry','Desktop retry from A, confirmed B and two cold boots')]:
        cells=[]
        for cpu in ('amd64','arm64'):
            item=receipt('slotrb'+step,cpu)
            if not item:
                cells.append('Pending')
                continue
            rec=json.loads(item[1].read_bytes())
            parent=verified.get(('picker',cpu)) if step=='back' else recovery.get(('back',cpu))
            if (not parent or (rec['parent'],rec['binding'])!=parent or rec['arch']!=cpu
                    or rec['cms']!=signed[0] or rec['index']!=packet['index'] or rec['physical_arm64']!='pending'):
                raise ValueError('R2 automatic recovery lineage')
            prior=json.loads((base/rec['parent']/'verified.json').read_bytes())
            if (any(rec[k]!=prior[k] for k in ('manifest','rescue','bundle','notes'))
                    or (step=='back' and (rec['original']!=rec['recovered'] or rec['picker_refusals']!=2
                        or rec['staged_stamp']!=prior['staged'] or rec['original']!={'A':prior['initial_A'],'B':prior['confirmed_B']}))
                    or (step=='retry' and rec['roots']!=prior['recovered'])):
                raise ValueError('R2 automatic recovery readback')
            recovery[step,cpu]=item[1].parent.name,rec['binding']
            times.append(item[0])
            cells.append('[Pass]('+item[1].as_uri()+')')
        rebuild_rows.append('| '+label+' | '+' | '.join(cells)+' |')
    audit=receipt('slotrbauto','both')
    if audit and len(recovery)==4:
        audit_doc=json.loads(audit[1].read_bytes())
        report_path=audit[1].parent/'Verified-results.md'
        if (audit_doc['index']==packet['index'] and audit_doc['cms']==signed[0]
                and set(audit_doc['tasks'])=={x[0] for x in recovery.values()} and report_path.is_file()):
            times.append(audit[0])
            rebuild_rows+=['','[Automatic rollback and retry report]('+report_path.as_uri()+')']
    personal=[]
    rebuild_rows+=['','| Signed R2 encrypted data recovery | x86-64 | ARM64 |','|---|---|---|']
    for stage,label in [('slotrbdisk','Wrong passphrase, encrypted partition comparison and recovery login'),
                        ('slotrbfiles','Offline restore, file hashes, permissions and cold reopen')]:
        cells=[]
        for cpu in ('amd64','arm64'):
            item=receipt(stage,cpu)
            if not item:
                cells.append('Pending')
                continue
            rec=json.loads(item[1].read_bytes())
            if (rec['arch']!=cpu or (rec['parent'],rec['binding'])!=recovery.get(('retry',cpu))
                    or rec['index']!=packet['index'] or rec['cms']!=signed[0] or rec['physical_arm64']!='pending'):
                raise ValueError('Signed R2 recovery source')
            source=json.loads((base/rec['parent']/'verified.json').read_bytes())
            if rec['notes']!=source['notes'] or rec['rescue']!=source['rescue']:
                raise ValueError('R2 recovery inputs')
            if stage=='slotrbdisk':
                st=rec['state']
                if (rec['refused']!=3 or not rec['account_refused'] or rec['unlocks']!=['recovery','disk']
                        or st['before_sha256']!=st['after_sha256'] or st['allocated_overlay_bytes_in_partition']!=0
                        or st['bytes']!=6979321856 or rec['root_B']!=source['roots']['B']):
                    raise ValueError('Encrypted disk results')
            elif (not rec['collision_refused'] or rec['uid']!=996 or rec['mode']!='0600'
                    or rec['root_A']!=source['roots']['A'] or rec['destination']!='1.3.10 A'):
                raise ValueError('Offline restore results')
            personal.append(item[1].parent.name)
            times.append(item[0])
            cells.append('[Pass]('+item[1].as_uri()+')')
        rebuild_rows.append('| '+label+' | '+' | '.join(cells)+' |')
    audit=receipt('slotrbrestoreaudit','both')
    if audit and len(personal)==4:
        report_path=audit[1].parent/'Verified-results.md'
        data=json.loads(audit[1].read_bytes())
        if (data['index']==packet['index'] and data['cms']==signed[0] and set(data['tasks'])==set(personal)
                and report_path.is_file()):
            times.append(audit[0])
            rebuild_rows+=['','[Encrypted disk and offline file recovery report]('+report_path.as_uri()+')']
    controls=[]
    rebuild_rows+=['','| Signed R2 update controls | x86-64 | ARM64 |','|---|---|---|']
    for stage,label in [('slotrbreject','Signer, architecture, payload, clock, CRL freshness and file permissions'),
                        ('slotrbcut','Interrupted write to B, recovery on A and saved files')]:
        cells=[]
        for cpu in ('amd64','arm64'):
            item=receipt(stage,cpu)
            if not item:
                cells.append('Pending')
                continue
            rec=json.loads(item[1].read_bytes())
            if (rec['arch']!=cpu or (rec['parent'],rec['binding'])!=verified.get(('clean',cpu))
                    or rec['index']!=packet['index'] or rec['cms']!=signed[0] or rec['physical_arm64']!='pending'):
                raise ValueError('R2 control identity')
            ref=json.loads((base/verified['picker',cpu][0]/'verified.json').read_bytes())
            if rec['bundle']!=ref['bundle'] or rec['rescue']!=ref['rescue']:
                raise ValueError('R2 control media')
            if stage=='slotrbreject':
                if (set(rec['refused'])!={'FOREIGN','WRONG_ARCH','DAMAGED','CLOCK','STALE_CRL'} or
                        not rec['mode_0400_refused'] or rec['approved_manifest']!=ref['manifest']):
                    raise ValueError('R2 refusal evidence')
            elif (rec['manifest']!=ref['manifest'] or rec['recovered_A']!=ref['initial_A'] or
                  rec['notes']!=ref['notes'] or rec['after']!=[rec['target'][0],rec['before'][1]]):
                raise ValueError('R2 interrupted write evidence')
            controls.append(item[1].parent.name)
            times.append(item[0])
            cells.append('[Pass]('+item[1].as_uri()+')')
        rebuild_rows.append('| '+label+' | '+' | '.join(cells)+' |')
    baseline_status='Both QEMU guests verified the owner-signed index and refused a changed copy.' if rows[-1].count('[Pass]')==2 else 'Installer and update signatures checked separately. Release-index validation remains open.'
    incident=base/'slotblank-arm64-1/arm64/install.log'
    issue=[]
    if incident.is_file() and 'cryptsetup refused' in incident.read_text(errors='replace'):
        issue=['**Open ARM64 incident.** [First blank install]('+incident.as_uri()+') stopped at recovery binding after provisioning. Any successful rerun is separate evidence. Intermittent UUID lookup failures were reproduced during partition discovery. The original error did not identify the failing call.','']
    diagnostic=[]
    for cpu in ('amd64','arm64'):
        entry=receipt('slotprobe',cpu)
        if not entry:continue
        doc=json.loads(entry[1].read_bytes())
        if doc.get('engineering_only') and doc['comparison_passes']==30:
            name='x86-64' if cpu=='amd64' else 'ARM64'
            diagnostic.append(f"[{name}]({entry[1].as_uri()}) · signed tool {doc['stock_passes']}/30 · test build 30/30")
    if diagnostic:
        binding_status=('The R2 package includes the recovery binding fix. The ARM64 incident remains open pending a clean installation from the signed R2 package.'
                        if len(signed)==2 and n==len(rebuild) else 'The test build is separate from the signed installer. The incident remains open on signed media.')
        if ('clean','arm64') in verified:
            binding_status='Recovery binding succeeded on a fresh ARM64 install from signed R2. This is one clean run of the replacement installer. The intermittent R1 failure is retained for follow-up.'
        issue+=['**Recovery binding comparison** · '+' · '.join(diagnostic)+'  ',binding_status,'']
    report=next((d for d in sorted(base.glob('slotreview-both-*/Verified-results.md'),reverse=True) if (d.parent/'serial.json').is_file() and json.loads((d.parent/'serial.json').read_bytes())['status']==0 and not json.loads((d.parent/'serial.json').read_bytes())['collisions']),None)
    if report:issue+=['[Earlier R1 CORE-06 results]('+report.as_uri()+')','']
    failures=[]
    for serial in sorted(base.glob('slotrbcut-*/serial.json')):
        meta=json.loads(serial.read_bytes())
        if meta['status'] or meta['collisions']:
            cpu=serial.parent.name.split('-')[1]
            log=serial.parent/cpu/'cut/control.log'
            times.append(meta['end'])
            if log.is_file() and 'Memory cgroup out of memory:' in log.read_text(errors='replace'):
                failures+=['**Open updater reliability blocker.** ['+serial.parent.name+']('+log.as_uri()+') lost the updater to memory pressure on 1.3.10 A before the planned interruption. A successful retry is separate evidence.','']
            else:
                failures+=['**Excluded interruption attempt.** ['+serial.parent.name+']('+serial.as_uri()+') requires review.','']
    decision=[]
    audit=receipt('slotrbaccept','both')
    if audit and len(controls)==4:
        data=json.loads(audit[1].read_bytes())
        path=audit[1].parent/'Verified-results.md'
        jobs={*personal,*controls,*(x[0] for x in verified.values()),*(x[0] for x in recovery.values()),
              *(receipt('slotrbcms',cpu)[1].parent.name for cpu in ('amd64','arm64'))}
        if (data['index']==packet['index'] and data['cms']==signed[0] and set(data['tasks'])==jobs
                and len(jobs)==20 and data['decision']=='blocked pending updater investigation and independent review' and path.is_file()):
            for key,name in [('report','Verified-results.md'),('admission','admission.json'),('audit','audit.json'),('evidence','evidence.sha256')]:
                if hashlib.sha256((path.parent/name).read_bytes()).hexdigest()!=data[key]:
                    raise ValueError('CORE-06 review evidence changed: '+name)
            times.append(audit[0])
            decision=['**CORE-06 · 20/20 signed R2 scenarios demonstrated across attempts. Acceptance blocked by the ARM64 worker failure and pending independent review.**',
                      '[Consolidated review and Beta blockers]('+path.as_uri()+') · [Admission decisions]('+(path.parent/'admission.json').as_uri()+')','',
                      'Current focus stays on CORE-06. Reproduce and diagnose the slot A updater failure first. Review revocation coverage, update behavior with low storage, SEC-13 provenance and QA-04 evidence independently. Beta remains blocked by CORE-01 kernel stability and integrated candidate testing. Closed x86-64 Beta also requires a dedicated hardware build, ThinkPad qualification and representative Alpha feedback. Physical ARM64 is a separate pending track.','']
    memory=[]
    stages_mem=[('slotmemprobe',cpu,'Measure stock slot A') for cpu in ('arm64','amd64')]
    stages_mem+=[('slotmembuild','both','Build and unit test both updater binaries')]
    stages_mem+=[('slotmemfix',cpu,'Exercise replacement updater') for cpu in ('arm64','amd64')]
    stages_mem+=[('slotmemreview','both','Review evidence and release boundary')]
    measured=0
    for kind,cpu,title in stages_mem:
        mem=receipt(kind,cpu)
        if not mem:continue
        record=json.loads(mem[1].read_bytes())
        if (record['index']!=packet['index'] or record['cms']!=signed[0] or record['arch']!=cpu
                or record['physical_arm64']!='pending'):raise ValueError('memory test identity')
        measured+=1
        label={'amd64':'x86-64','arm64':'ARM64','both':'Both'}[cpu]
        if kind=='slotmemprobe':
            label+=' · '+('worker killed' if record['killed'] else 'installed')
        path=mem[1] if kind!='slotmemreview' else mem[1].parent/'Verified-results.md'
        if not path.is_file():raise ValueError('memory report missing')
        if kind=='slotmemfix':
            w=record['monitor']
            if (record['release'] or not record['variant'] or w['limits']!=['33554432','67108864']
                    or w['killed'] or w['result'] or record['picker']!='confirmed B after retry'):
                raise ValueError('memory trial scope')
        if kind=='slotmemreview':
            for name,key in [('Verified-results.md','report'),('review.json','details'),('evidence.sha256','evidence')]:
                if hashlib.sha256((path.parent/name).read_bytes()).hexdigest()!=record[key]:
                    raise ValueError('memory review changed')
            details=json.loads((path.parent/'review.json').read_bytes())
            for target,row in details['tests'].items():
                if row['test']!=receipt('slotmemfix',target)[1].parent.name:
                    raise ValueError('wrong memory trial')
                old=row['original']
                new=row['variant']
                memory.append(f"- {'ARM64' if target=='arm64' else 'x86-64'} · sampled worker peak {old['peak_bytes']/2**20:.2f} → {new['peak_bytes']/2**20:.2f} MiB · hard-limit events {old['max_events']} → {new['max_events']}")
            if decision:decision[-2]='Next within CORE-06, qualify signed installers with the repaired starting updater. Include revocation and low-space checks, QA-04, SEC-13 and independent review. The earlier x86-64 panic and representative Alpha feedback remain open.'
        memory.append('- '+title+' · ['+label+']('+path.as_uri()+')')
        times.append(mem[0])
    if memory:
        memory=[f'**CORE-06 · Updater memory investigation · {measured}/{len(stages_mem)} stages recorded**','',*memory,'',
                'The repair is an engineering variant. Signed R2 remains unchanged. Keep Beta on hold pending signed qualification and independent review.','']
    preflight=[]
    signed_parent={}
    for step,cpus,title in [('stage',['both'],'Authenticate R2 and both tested A roots'),
                            ('make',['arm64','amd64'],'Rebuild the installer template'),
                            ('boot',['arm64','amd64'],'Boot rescue, inspect A and refuse the old signature'),
                            ('kit',['both'],'Check the two-file offline rescue signing kit')]:
        for target in cpus:
            done_job=receipt('slotr3'+step,target)
            if not done_job:continue
            timestamp,file=done_job
            doc=json.loads(file.read_bytes())
            if (doc['index']!=packet['index'] or doc['cms']!=signed[0] or doc['release']
                    or doc['arch']!=target or doc['candidate']!='1.3.19 R3' or doc['physical_arm64']!='pending'):
                raise ValueError('R3 parent mismatch')
            if step=='stage':signed_parent=doc['inputs']
            if step in ('make','boot') and doc['root_sha256']!=signed_parent[target]['root_sha256']:
                raise ValueError('R3 starting system mismatch')
            if step=='boot' and not doc['old_refused']:raise ValueError('R3 old pin accepted')
            if step=='kit':
                file=file.parent/'Verified-results.md'
                if hashlib.sha256(file.read_bytes()).hexdigest()!=doc['report']:raise ValueError('R3 kit report changed')
            label={'amd64':'x86-64','arm64':'ARM64','both':'Both'}[target]
            preflight.append(f'- {title} · [{label}]({file.as_uri()})')
            times.append(timestamp)
    if preflight:
        pending='Offline rescue signatures pending. After sealing, verify clean installation and the first update on both architectures.' if len(preflight)==6 else 'Rebuild and verification underway.'
        preflight=[f'**CORE-06 · 1.3.19 R3 installer preparation · {len(preflight)}/6 stages verified**','',*preflight,'',pending+' The original signed R2 is unchanged. Physical ARM64 remains pending.','']
    trials=[]
    for step,targets,title in [('auth',['both'],'Authenticate rescue signatures and reject altered and swapped pins'),
                               ('seal',['arm64','amd64'],'Seal fresh media and verify in rescue'),
                               ('clean',['arm64','amd64'],'Provision an empty disk and cold boot A'),
                               ('memory',['arm64','amd64'],'Measure updater and recover from an interrupted write'),
                               ('picker',['arm64','amd64'],'Install 1.3.19 via desktop and boot B'),
                               ('revert',['arm64','amd64'],'Roll back to A and reopen both notes'),
                               ('review',['both'],'Review signed installer evidence')]:
        for cpu in targets:
            item=receipt('slotr3'+step,cpu)
            if not item:continue
            dt,f=item
            proof=json.loads(f.read_bytes())
            if (proof['candidate']!='1.3.19 R3' or proof['arch']!=cpu or proof['release'] or
                proof['request']!='a6f4b862a9799c350f5422169c6acbc30a94d61be553e7f1322c0f2005b5dca2'
                or proof['physical_arm64']!='pending'):raise ValueError('R3 signing evidence')
            label={'amd64':'x86-64','arm64':'ARM64','both':'Both'}[cpu]
            detail=''
            if step=='memory':
                detail=f" · sampled peak {proof['peak']/1048576:.2f} MiB · hard-limit events {proof['max_events']}"
            if step=='review':
                f=f.parent/'Verified-results.md'
                if hashlib.sha256(f.read_bytes()).hexdigest()!=proof['report']:raise ValueError('R3 review')
            trials.append(f'- {title} · [{label}]({f.as_uri()}){detail}')
            times.append(dt)
    if trials:
        summary=[]
        if len(trials)==12:
            summary=['Both signed R3 installations completed the full update and recovered from a separate partial write. Neither updater reached the hard limit in the recorded samples. Both desktops confirmed B and returned to A by operator rollback.','']
        preflight=[f'**CORE-06 · 1.3.19 R3 signed installer checks · {len(trials)}/12 stages verified**','',*trials,'',*summary,
                   'The rescue signatures cover the new templates. The original signed 1.3.19 updates are unchanged. Physical ARM64 remains pending.','',
                   *preflight[:-2]]
        preflight+=['### Historical R2 evidence and original blocker','']
    fallback_rows=[]
    for cpu,label in [('arm64','ARM64'),('amd64','x86-64')]:
        item=receipt('slotr3back',cpu)
        if not item:continue
        dt,f=item
        rec=json.loads(f.read_bytes())
        parent=receipt('slotr3picker',cpu)[1]
        picker=json.loads(parent.read_bytes())
        if (rec['candidate']!='1.3.19 R3' or rec['arch']!=cpu or rec['release'] or rec['physical_arm64']!='pending'
                or rec['parent']!=parent.parent.name or rec['staged_stamp']!=picker['staged']
                or any(rec[k]!=picker[k] for k in ('signature','request','rescue','bundle','binding','notes','manifest'))
                or rec['original']!=rec['recovered'] or rec['recovered']!=dict(A=picker['initial_A'],B=picker['confirmed_B'])
                or rec['picker_refusals']!=2 or rec['boots']!=['B failed 1.3.19','A healthy 1.3.10','A cold 1.3.10','A Files 1.3.10']):
            raise ValueError('R3 fallback evidence')
        times.append(dt)
        fallback_rows.append(f'- [{label}]({f.as_uri()}) · B failed before confirmation. A recovered automatically, passed a cold boot, refused the invalid update and reopened both notes.')
    if fallback_rows:
        item=receipt('slotr3auto','both')
        status='Waiting for the remaining target or the combined evidence review.'
        if item:
            dt,f=item
            audit=json.loads(f.read_bytes())
            report=f.parent/'Verified-results.md'
            if (len(fallback_rows)!=2 or audit['candidate']!='1.3.19 R3' or audit['release']
                    or audit['physical_arm64']!='pending' or hashlib.sha256(report.read_bytes()).hexdigest()!=audit['report']
                    or audit['jobs']!={cpu:receipt('slotr3back',cpu)[1].parent.name for cpu in ('arm64','amd64')}):
                raise ValueError('R3 fallback summary')
            times.append(dt)
            status=f'[Combined review]({report.as_uri()}) · Both partition hashes matched on each target.'
        preflight=[f'**CORE-06 · R3 automatic rollback · {len(fallback_rows)}/2 QEMU targets verified**','',*fallback_rows,'',status,'',*preflight]
    retries={}
    retry_rows=[]
    for cpu,label in [('arm64','ARM64'),('amd64','x86-64')]:
        item=receipt('slotr3retry',cpu)
        if not item:continue
        dt,f=item
        rec=json.loads(f.read_bytes())
        parent=receipt('slotr3back',cpu)[1]
        recovered=json.loads(parent.read_bytes())
        if (rec['candidate']!='1.3.19 R3' or rec['arch']!=cpu or rec['release'] or rec['physical_arm64']!='pending'
                or rec['parent']!=parent.parent.name or rec['recovered_stamp']!=recovered['disk']
                or rec['chain'][5:]!=recovered['chain'] or rec['roots']!=recovered['recovered']
                or any(rec[k]!=recovered[k] for k in ('signature','request','rescue','bundle','binding','notes','manifest'))
                or rec['boots']!=['A recovered 1.3.10','B confirmed 1.3.19','B ordinary 1','B ordinary 2']):
            raise ValueError('R3 retry evidence')
        retries[cpu]=f.parent.name
        retry_rows.append(f'- [{label}]({f.as_uri()}) · One picker submission on recovered A. B confirmed 1.3.19 and reopened both notes on two more boots.')
        times.append(dt)
    if retries:
        item=receipt('slotr3retryaudit','both')
        status='Pending completion of both targets and the combined review.'
        if item:
            dt,f=item
            audit=json.loads(f.read_bytes())
            report=f.parent/'Verified-results.md'
            if (len(retries)!=2 or audit['jobs']!=retries or audit['candidate']!='1.3.19 R3' or audit['release']
                    or audit['physical_arm64']!='pending' or hashlib.sha256(report.read_bytes()).hexdigest()!=audit['report']):
                raise ValueError('R3 retry summary')
            times.append(dt)
            status=f'[Combined retry review]({report.as_uri()}) · Both slot hashes matched. Physical ARM64 remains pending.'
        preflight=[f'**CORE-06 · R3 desktop retry after automatic rollback · {len(retries)}/2 QEMU targets verified**','',*retry_rows,'',status,'',*preflight]
    package_rows=[]
    cutoff=''
    for stage,cpu,title in [('freeze','both','Freeze eight artifacts and the R3 index'),
                            ('check','arm64','ARM64 QEMU readback and both ext4 checks'),
                            ('check','amd64','x86-64 QEMU readback and both ext4 checks'),
                            ('indexkit','both','Offline signing kit and refusal checks')]:
        item=receipt('slotr3'+stage,cpu)
        if not item:break
        dt,f=item
        rec=json.loads(f.read_bytes())
        run=json.loads((f.parent/'serial.json').read_bytes())
        if (rec['candidate']!='managed-alpha-1-3-19-qemu-r3' or rec['arch']!=cpu or rec['release']
                or rec['physical_arm64']!='pending' or rec['cms']!='pending' or run['start']<cutoff):
            raise ValueError('R3 package stage')
        cutoff=dt
        if stage=='freeze':
            frozen_r3=rec
            if len(rec['stamps'])!=10:raise ValueError('R3 package size')
        if (rec['index'],rec['checksums'])!=(frozen_r3['index'],frozen_r3['checksums']):
            raise ValueError('Changed R3 index')
        if stage=='check' and (not rec['artifact_readback'] or rec['ext4']!=['C2ROOT','C2PAYLOAD']
                or rec['phase']!='preflight' or hashlib.sha256((f.parent/(cpu+'.serial.log')).read_bytes()).hexdigest()!=rec['serial_sha256']):
            raise ValueError('R3 guest receipt')
        if stage=='indexkit':
            f=f.parent/'Verified-results.md'
            if (hashlib.sha256(f.read_bytes()).hexdigest()!=rec['report']
                    or hashlib.sha256((Path(rec['path'])/'SHA256SUMS').read_bytes()).hexdigest()!=rec['kit_manifest']):
                raise ValueError('R3 signing packet')
        times.append(dt)
        package_rows.append(f'- [{title}]({f.as_uri()})')
    if package_rows:
        preflight=[f'**CORE-06 · 1.3.19 R3 package · {len(package_rows)}/4 stages verified**','',*package_rows,'',
            f"Release index SHA-256 `{frozen_r3['index']}`",'',
            'The signing packet was verified separately from the signed index. Physical ARM64 remains pending. Beta remains on hold.','',*preflight]
    control=receipt('slotr3replay','both')
    if control:
        dt,f=control
        rec=json.loads(f.read_bytes())
        if (len(package_rows)!=4 or rec['index']!=frozen_r3['index'] or not rec['old_signature_refused']
                or not rec['original_accepted'] or rec['reason']!='CMS_verify:content verify error'
                or json.loads((f.parent/'serial.json').read_bytes())['start']<cutoff):
            raise ValueError('R3 replay control')
        times.append(dt)
        cutoff=dt
        details=[f'- [Host control]({f.as_uri()}) · R2 signature accepted for R2 and refused for R3.']
        guest_jobs={}
        cms_hash=None
        for cpu,label in [('arm64','ARM64'),('amd64','x86-64')]:
            item=receipt('slotr3cms',cpu)
            if not item:break
            dt,f=item
            rec=json.loads(f.read_bytes())
            if (json.loads((f.parent/'serial.json').read_bytes())['start']<cutoff or rec['phase']!='signed'
                    or rec['candidate']!=frozen_r3['candidate'] or rec['index']!=frozen_r3['index']
                    or rec['arch']!=cpu or rec['physical_arm64']!='pending' or rec['release']
                    or not rec['accepted'] or not rec['altered_refused'] or rec['altered_index']==rec['index']
                    or rec['reason']!='CMS_verify:content verify error' or len(set(rec['guest_checked']))!=6
                    or rec['cms']!=(cms_hash or rec['cms']) or not re.fullmatch('[0-9a-f]{64}',rec['cms'])
                    or hashlib.sha256((f.parent/(cpu+'.serial.log')).read_bytes()).hexdigest()!=rec['serial_sha256']):
                raise ValueError('R3 signed guest verification')
            cms_hash=rec['cms']
            guest_jobs[cpu]=f.parent.name
            cutoff=dt
            times.append(dt)
            details.append(f'- [{label}]({f.as_uri()}) · Enrolled CMS verified, altered index refused and six artifacts read back.')
        summary='Guest verification in progress.' if len(guest_jobs)<2 else 'Combined evidence review pending.'
        item=receipt('slotr3cmsaudit','both')
        if item:
            dt,f=item
            rec=json.loads(f.read_bytes())
            report=f.parent/'Verified-results.md'
            if (len(guest_jobs)!=2 or rec['jobs']!=guest_jobs or rec['index']!=frozen_r3['index']
                    or rec['cms']!=cms_hash or rec['coverage']!=8 or rec['physical_arm64']!='pending' or rec['release']
                    or json.loads((f.parent/'serial.json').read_bytes())['start']<cutoff
                    or hashlib.sha256(report.read_bytes()).hexdigest()!=rec['report']):
                raise ValueError('R3 CMS combined evidence')
            times.append(dt)
            summary=f'[Combined review]({report.as_uri()}) · All eight artifacts covered.'
        preflight=[f'**CORE-06 · 1.3.19 R3 signed index · {len(guest_jobs)}/2 QEMU targets verified**','',*details,'',
                   summary+' Physical ARM64 remains pending. Beta remains on hold.','',*preflight]
    signed_install=receipt('slotr3cmsaudit','both')
    if signed_install:
        cutoff=signed_install[0]
        signed_runs={}
        install_rows=[]
        for stage,title,desktop in [('clean','Fresh A, recovery record and both previews','1.3.10 A'),
                                     ('picker','Signed picker update, B confirmation and both previews','1.3.19 B'),
                                     ('revert','Operator rollback, picker cancel and both previews','1.3.10 A')]:
            for cpu,label in [('arm64','ARM64'),('amd64','x86-64')]:
                item=receipt('slotr3live'+stage,cpu)
                if not item:continue
                dt,f=item
                rec=json.loads(f.read_bytes())
                run=json.loads((f.parent/'serial.json').read_bytes())
                if (run['start']<=cutoff or rec['index']!=frozen_r3['index'] or rec['cms']!=cms_hash
                        or rec['arch']!=cpu or rec['candidate']!=frozen_r3['candidate'] or rec['desktop']!=desktop
                        or rec['release'] or rec['physical_arm64']!='pending' or not rec['transcripts']
                        or not re.fullmatch('[a-f0-9]{64}',rec['binding']) or set(rec['notes'])!={'maple.txt','willow.txt'}):
                    raise ValueError('R3 signed install receipt')
                if stage=='clean':
                    if not rec['fresh'] or rec['fsck_passes']!=[5,5] or rec['export_bytes']!=9332326400:
                        raise ValueError('R3 installation checks')
                else:
                    parent,proof=signed_runs[cpu,'clean' if stage=='picker' else 'picker']
                    if rec['parent']!=parent or any(proof[k]!=rec[k] for k in ('binding','rescue','signature','notes','update_sha256')):
                        raise ValueError('R3 chain')
                    if stage=='picker' and (rec['initial_A']!=proof['initial_A'] or rec['bundle']!=rec['update_sha256']):
                        raise ValueError('R3 picker')
                    if stage=='revert' and (not rec['picker_review_cancel'] or rec['restored_A']!=proof['initial_A']
                                             or rec['retained_B']!=proof['confirmed_B']):
                        raise ValueError('R3 rollback')
                signed_runs[cpu,stage]=f.parent.name,rec
                install_rows.append(f'- [{label} · {desktop}]({f.as_uri()}) · {title}.')
                times.append(dt)
                cutoff=dt
        if install_rows:
            status='Combined evidence review pending.' if len(install_rows)==6 else 'Rehearsal in progress.'
            item=receipt('slotr3livesummary','both')
            if item:
                dt,f=item
                rec=json.loads(f.read_bytes())
                report=f.parent/'Verified-results.md'
                if (len(install_rows)!=6 or rec['index']!=frozen_r3['index'] or rec['cms']!=cms_hash
                        or rec['jobs']!=[j for j,_ in signed_runs.values()] or rec['release']
                        or rec['physical_arm64']!='pending' or json.loads((f.parent/'serial.json').read_bytes())['start']<=cutoff
                        or hashlib.sha256(report.read_bytes()).hexdigest()!=rec['report']):
                    raise ValueError('R3 rehearsal review')
                times.append(dt)
                status=f'[Combined evidence]({report.as_uri()}) · Both fresh installations passed operator rollback.'
            preflight=[f'**CORE-06 · Signed 1.3.19 R3 clean-install rehearsal · {len(install_rows)}/6 checks verified**','',
                       *install_rows,'',status+' Physical ARM64 remains pending. Beta remains on hold.','',*preflight]
    installed=receipt('slotr3livesummary','both')
    if installed:
        cutoff=installed[0]
        records={}
        live_rows=[]
        reviews={}
        for step,review,title in [('back','auto','Failed B, automatic return to A and both notes'),
                                  ('retry','retryaudit','One picker retry, confirmed B and both notes on two further boots')]:
            jobs={}
            for cpu,label in [('arm64','ARM64'),('amd64','x86-64')]:
                item=receipt('slotr3live'+step,cpu)
                if not item:break
                dt,f=item
                v=json.loads(f.read_bytes())
                parent,prev=signed_runs[cpu,'picker'] if step=='back' else records[cpu]
                if (json.loads((f.parent/'serial.json').read_bytes())['start']<=cutoff or v['parent']!=parent
                        or v['physical_arm64']!='pending' or v['release'] or v['arch']!=cpu
                        or any(v[k]!=prev[k] for k in ('candidate','index','cms','rescue','signature','notes','binding','bundle','manifest'))):
                    raise ValueError('Signed R3 recovery source')
                if step=='back':
                    if (v['staged_stamp']!=prev['staged'] or v['original']!=v['recovered']
                            or v['recovered']!={'A':prev['initial_A'],'B':prev['confirmed_B']}
                            or v['picker_refusals']!=2 or v['boots']!=['B failed 1.3.19','A healthy 1.3.10','A cold 1.3.10','A Files 1.3.10']):
                        raise ValueError('Signed R3 fallback evidence')
                    records[cpu]=f.parent.name,v
                elif (v['recovered_stamp']!=prev['disk'] or v['roots']!=prev['recovered']
                        or v['rollback_audit']!=reviews['auto'] or v['chain'][5:]!=prev['chain']
                        or v['boots']!=['A recovered 1.3.10','B confirmed 1.3.19','B ordinary 1','B ordinary 2']):
                    raise ValueError('Signed R3 retry evidence')
                jobs[cpu]=f.parent.name
                live_rows.append(f'- [{label}]({f.as_uri()}) · {title}.')
                cutoff=dt
                times.append(dt)
            item=receipt('slotr3live'+review,'both')
            if not item:break
            dt,f=item
            v=json.loads(f.read_bytes())
            report=f.parent/'Verified-results.md'
            if (len(jobs)!=2 or v['jobs']!=jobs or v['cms']!=cms_hash or v['index']!=frozen_r3['index']
                    or v['physical_arm64']!='pending' or v['release']
                    or json.loads((f.parent/'serial.json').read_bytes())['start']<=cutoff
                    or hashlib.sha256(report.read_bytes()).hexdigest()!=v['report']
                    or hashlib.sha256((f.parent/'audit.json').read_bytes()).hexdigest()!=v['audit']):
                raise ValueError('Signed R3 recovery review')
            reviews[review]=v['audit']
            name='Automatic rollback' if step=='back' else 'Picker retry'
            live_rows.append(f'[{name} review]({report.as_uri()})')
            cutoff=dt
            times.append(dt)
        if live_rows:
            count=sum(row.startswith('- ') for row in live_rows)
            status='Recovery and retry checks in progress.'
            if 'retryaudit' in reviews:status='Automatic fallback and retry passed on both signed R3 installations.'
            preflight=[f'**CORE-06 · Signed 1.3.19 R3 automatic recovery and picker retry · {count}/4 QEMU checks verified**','',
                       *live_rows,'',status+' Physical ARM64 remains pending. Beta remains on hold.','',*preflight]
    retry_review=receipt('slotr3liveretryaudit','both')
    if retry_review:
        cutoff,f=retry_review
        verified_retry=json.loads(f.read_bytes())
        recovery_rows=[]
        recovered_jobs=[]
        for step,title in [('disk','Three refusals, unchanged encrypted partition and both unlock methods on B'),
                           ('files','Read-only export, protected restore and both notes reopened on A')]:
            for cpu,label in [('arm64','ARM64'),('amd64','x86-64')]:
                item=receipt('slotr3live'+step,cpu)
                if not item:continue
                dt,f=item
                rec=json.loads(f.read_bytes())
                parent=receipt('slotr3liveretry',cpu)[1]
                prior=json.loads(parent.read_bytes())
                if (rec['parent']!=parent.parent.name or rec['reviewed_retry']!=verified_retry['audit']
                        or json.loads((f.parent/'serial.json').read_bytes())['start']<=cutoff
                        or rec['source_chain']!=prior['chain'] or rec['source_stamp']!=prior['disk']
                        or rec['release'] or rec['physical_arm64']!='pending' or not rec['credentials_checked']
                        or not rec['transcripts'] or any(rec[k]!=prior[k] for k in
                        ('index','cms','arch','candidate','rescue','binding','signature','notes'))):
                    raise ValueError('R3 Personal recovery source')
                if step=='disk':
                    state=rec['state']
                    if (state['before_sha256']!=state['after_sha256'] or state['bytes']!=6979321856
                            or state['allocated_overlay_bytes_in_partition']!=0 or rec['refused']!=3
                            or not rec['account_refused'] or rec['unlocks']!=['recovery','disk']
                            or rec['root_B']!=prior['roots']['B']):
                        raise ValueError('R3 disk unlock checks')
                elif (rec['source']!='1.3.19 B' or rec['destination']!='1.3.10 A' or rec['root_A']!=prior['roots']['A']
                        or rec['uid']!=996 or rec['mode']!='0600' or not rec['collision_refused']
                        or set(rec['logs'])!={'export','restore'} or not re.fullmatch('[a-f0-9]{64}',rec['transfer'])):
                    raise ValueError('R3 offline file restore checks')
                times.append(dt)
                cutoff=dt
                recovered_jobs.append(f.parent.name)
                recovery_rows.append(f'- [{label}]({f.as_uri()}) · {title}.')
        if recovery_rows:
            status='Recovery checks in progress.' if len(recovered_jobs)<4 else 'Combined evidence review pending.'
            item=receipt('slotr3liverestoreaudit','both')
            if item:
                dt,f=item
                rec=json.loads(f.read_bytes())
                report=f.parent/'Verified-results.md'
                if (len(recovered_jobs)!=4 or rec['tasks']!=recovered_jobs or rec['index']!=verified_retry['index']
                        or rec['cms']!=verified_retry['cms'] or rec['physical_arm64']!='pending' or rec['release']
                        or json.loads((f.parent/'serial.json').read_bytes())['start']<=cutoff
                        or hashlib.sha256(report.read_bytes()).hexdigest()!=rec['report']
                        or hashlib.sha256((f.parent/'SHA256SUMS').read_bytes()).hexdigest()!=rec['checksums']):
                    raise ValueError('R3 recovery audit')
                times.append(dt)
                status=f'[Combined evidence]({report.as_uri()}) · Tested intact encrypted disks and command-line rescue.'
            preflight=[f'**CORE-06 · Signed 1.3.19 R3 encrypted disk and offline file recovery · {len(recovered_jobs)}/4 QEMU checks verified**','',
                       *recovery_rows,'',status+' Physical ARM64 remains pending. Beta remains on hold.','',*preflight]
    last_recovery=receipt('slotr3liverestoreaudit','both')
    if last_recovery:
        cutoff=last_recovery[0]
        control_jobs=[]
        control_rows=[]
        for step,title in [('reject','Five update refusals, staged permissions and valid control'),
                           ('cut','Partial B, unchanged A, both notes reopened after restart')]:
            for cpu,label in [('arm64','ARM64'),('amd64','x86-64')]:
                item=receipt('slotr3live'+step,cpu)
                if not item:continue
                dt,f=item
                rec=json.loads(f.read_bytes())
                parent,clean=signed_runs[cpu,'clean']
                picker=signed_runs[cpu,'picker'][1]
                if (rec['parent']!=parent or rec['source_disk']!=clean['disk'] or rec['expected_notes']!=clean['notes']
                        or json.loads((f.parent/'serial.json').read_bytes())['start']<=cutoff
                        or rec['release'] or rec['physical_arm64']!='pending' or not rec['transcripts']
                        or rec['bundle']!=picker['bundle'] or any(rec[k]!=clean[k] for k in
                        ('index','cms','arch','candidate','rescue','binding','signature','update_sha256'))):
                    raise ValueError('R3 update control source')
                if step=='reject':
                    if (set(rec['refused'])!={'FOREIGN','WRONG_ARCH','DAMAGED','CLOCK','STALE_CRL'}
                            or not rec['mode_0400_refused'] or rec['approved_manifest']!=picker['manifest']
                            or rec['inputs']['managed-alpha-update.raucb']!=picker['bundle']
                            or set(rec['unchanged'])!={'A','B','grubenv','maple.txt','willow.txt'}):
                        raise ValueError('R3 refusal checks')
                elif (rec['recovered_A']!=clean['initial_A'] or rec['notes']!=clean['notes']
                        or rec['manifest']!=picker['manifest'] or not rec['recovered_B_unchanged']
                        or rec['partial_B']==rec['initial_B'] or rec['before'][0]==rec['after'][0]
                        or rec['after']!=[rec['target'][0],rec['before'][1]] or rec['after']==rec['target']):
                    raise ValueError('R3 interruption checks')
                times.append(dt)
                cutoff=dt
                control_jobs.append(f.parent.name)
                control_rows.append(f'- [{label}]({f.as_uri()}) · {title}.')
        if control_rows:
            control_status='Testing in progress.' if len(control_jobs)<4 else 'Combined evidence review pending.'
            item=receipt('slotr3livecontrolaudit','both')
            if item:
                dt,f=item
                rec=json.loads(f.read_bytes())
                report=f.parent/'Verified-results.md'
                if (len(control_jobs)!=4 or rec['tasks']!=control_jobs or rec['index']!=clean['index']
                        or rec['cms']!=clean['cms'] or rec['physical_arm64']!='pending' or rec['release']
                        or json.loads((f.parent/'serial.json').read_bytes())['start']<=cutoff
                        or hashlib.sha256(report.read_bytes()).hexdigest()!=rec['report']
                        or hashlib.sha256((f.parent/'SHA256SUMS').read_bytes()).hexdigest()!=rec['checksums']):
                    raise ValueError('R3 control audit')
                times.append(dt)
                control_status=f'[Combined evidence]({report.as_uri()}) · Consolidated CORE-06 review pending.'
            preflight=[f'**CORE-06 · Signed 1.3.19 R3 invalid and interrupted updates · {len(control_jobs)}/4 QEMU checks verified**','',
                       *control_rows,'',control_status+' Physical ARM64 remains pending. Beta remains on hold.','',*preflight]
    controls_done=receipt('slotr3livecontrolaudit','both')
    if controls_done:
        cutoff,f=controls_done
        prior=json.loads(f.read_bytes())
        inspections=[]
        evidence_rows=[]
        for cpu,label in [('arm64','ARM64'),('amd64','x86-64')]:
            item=receipt('slotr3rootcheck',cpu)
            if not item:continue
            dt,f=item
            rec=json.loads(f.read_bytes())
            parent=receipt('slotr3liveretry',cpu)[1]
            if (rec['parent']!=parent.parent.name or rec['arch']!=cpu or rec['roots']!=json.loads(parent.read_bytes())['roots']
                    or rec['helper_present'] or rec['physical_arm64']!='pending' or rec['release']
                    or any(rec[k]!=prior[k] for k in ('index','cms','candidate'))
                    or json.loads((f.parent/'serial.json').read_bytes())['start']<=cutoff
                    or hashlib.sha256((f.parent/'inspection.log').read_bytes()).hexdigest()!=rec['inspection']):
                raise ValueError('R3 offline root inspection')
            times.append(dt)
            cutoff=dt
            inspections.append(f.parent.name)
            evidence_rows.append(f'- [{label}]({f.as_uri()}) · A and B full partition hashes matched. Both boot images lack fsck.squashfs.')
        item=receipt('slotr3accept','both')
        if item:
            dt,f=item
            rec=json.loads(f.read_bytes())
            report=f.parent/'Verified-results.md'
            if (len(inspections)!=2 or rec['inspections']!=inspections or rec['physical_arm64']!='pending' or rec['release']
                    or any(rec[k]!=prior[k] for k in ('index','cms','candidate'))
                    or json.loads((f.parent/'serial.json').read_bytes())['start']<=cutoff
                    or len(set(rec['tasks']))!=20 or rec['beta']!='blocked'
                    or any(hashlib.sha256((f.parent/p).read_bytes()).hexdigest()!=rec[k] for k,p in
                           [('report','Verified-results.md'),('audit','audit.json'),('admission','admission.json'),('evidence','evidence.sha256')])):
                raise ValueError('R3 acceptance review')
            times.append(dt)
            preflight=[line.replace('Consolidated CORE-06 review pending.', 'Reviewed in the R3 assessment above.') for line in preflight]
            decision=[line.replace('Next within CORE-06, qualify signed installers with the repaired starting updater.', 'R3 subsequently qualified the repaired starting updater for these workflows.') for line in decision]
            memory=[line.replace('Keep Beta on hold pending signed qualification and independent review.', 'See the signed R3 assessment above for follow-up.') for line in memory]
            evidence_rows.extend(['',f'**[Consolidated review]({report.as_uri()}) · 20/20 signed QEMU checks verified** · 10 per architecture. This reviews existing results. It does not grant formal acceptance.',
                '',f'Installed roots skipped {rec["skipped"]} SquashFS checks across the reviewed logs. Rescue ext4 checks are separate. Before closing CORE-06, review boot integrity, test low-space refusal and retry, and verify refusal of a revoked test signer using isolated credentials.',
                '',f'**Beta blocked** · [Admission evidence]({(f.parent/"admission.json").as_uri()}) · CORE-01 kernel stability, QA-04 independent review, SEC-13 provenance, candidate-wide regression and app coverage, hardware qualification and independent Alpha feedback remain open. Physical ARM64 pending.'])
        if inspections:
            preflight=[f'**CORE-06 · Signed 1.3.19 R3 offline root inspection · {len(inspections)}/2 architectures**','',*evidence_rows,'',*preflight]
    reviewed=receipt('slotr3accept','both')
    if reviewed:
        prior=json.loads(reviewed[1].read_bytes())
        guard_runs={}
        guard_rows=[]
        chronology=[]
        for stage,title in [('build','Guarded boot copy prepared'),('boot','Both slots verified before unlock, both notes reopened'),
                            ('fault','Damaged root, wrong slot, missing verifier and short read refused')]:
            for cpu,label in [('arm64','ARM64'),('amd64','x86-64')]:
                item=receipt('slotr3guard'+stage,cpu)
                if not item:continue
                dt,f=item
                g=json.loads(f.read_bytes())
                serial=json.loads((f.parent/'serial.json').read_bytes())
                if (g['source_index']!=prior['index'] or g['source_cms']!=prior['cms'] or g['arch']!=cpu
                        or g['candidate']!=prior['candidate'] or not g['variant'] or g['release']
                        or g['physical_arm64']!='pending' or serial['start']<=reviewed[0]):
                    raise ValueError('Guarded root test identity')
                if stage=='build':
                    if hashlib.sha256((f.parent/'assembly.log').read_bytes()).hexdigest()!=g['assembly']:
                        raise ValueError('Guard build')
                else:
                    job,build_proof=guard_runs['build',cpu]
                    if (g['base']!=job or g['policy']!=build_proof['policy'] or g['reference']!=build_proof['reference']
                        or (stage=='boot' and set(g['valid'])!={'A','B'})
                        or (stage=='fault' and {'damaged','wrong','missing','short'}!=set(g['refused']))):
                        raise ValueError('Guarded root results')
                guard_runs[stage,cpu]=(f.parent.name,g)
                chronology.append((serial['start'],dt))
                times.append(dt)
                guard_rows.append(f'- [{label}]({f.as_uri()}) · {title}.')
        if guard_rows:
            ordered=sorted(chronology)
            if any(a[1]>=b[0] for a,b in zip(ordered,ordered[1:])):raise ValueError('Guard test overlap')
            latest='Engineering checks in progress.'
            item=receipt('slotr3guardreview','both')
            if item:
                dt,f=item
                g=json.loads(f.read_bytes())
                report=f.parent/'Verified-results.md'
                if (len(guard_runs)!=6 or set(g['tasks'])!={j for j,_ in guard_runs.values()}
                    or g['boots']!=4 or g['refusals']!=8 or g['policy']!=guard_runs['build','arm64'][1]['policy']
                    or any(hashlib.sha256((f.parent/p).read_bytes()).hexdigest()!=g[k] for k,p in
                           [('checksums','SHA256SUMS'),('audit','audit.json')])
                    or json.loads((f.parent/'serial.json').read_bytes())['start']<=ordered[-1][1]
                    or g['source_index']!=prior['index'] or g['source_cms']!=prior['cms'] or not g['variant']
                    or g['release'] or g['physical_arm64']!='pending'
                    or hashlib.sha256(report.read_bytes()).hexdigest()!=g['report']):
                    raise ValueError('Guard review')
                times.append(dt)
                latest=f'[Test report]({report.as_uri()}) · 4/4 normal boots and 8/8 fault scenarios passed on the engineering copies. A new signed build and an authenticated boot and update path remain pending.'
            preflight=[f'**CORE-06 · R3 SquashFS boot integrity · {len(guard_rows)}/6 disposable QEMU stages**','',
                       *guard_rows,'',latest+' Signed R3 remains unchanged. Physical ARM64 pending. Beta on hold.','',*preflight]
    probe=receipt('slotr4probe','arm64')
    if probe:
        dt,f=probe
        pv=json.loads(f.read_bytes())
        if hashlib.sha256((f.parent/'loader.log').read_bytes()).hexdigest()!=pv['probe'] or not pv['variant']:
            raise ValueError('ARM64 loader probe')
        times.append(dt)
        lines=[f'- [ARM64 loader probe]({f.as_uri()}) · Compressed kernel reached verified B on a disposable R3 copy.']
        r4={}
        spans=[]
        for phase,title in [('make','Installer rebuilt'),('boot','Read-only rescue and old signature refusal'),
                            ('trial','Both slot boots and Files on disposable copies'),('fault','Four boot fault checks'),
                            ('kit','Offline rescue signing kit and evidence review')]:
            for cpu in (['both'] if phase=='kit' else ['arm64','amd64']):
                item=receipt('slotr4'+phase,cpu)
                if not item:continue
                dt,f=item
                v=json.loads(f.read_bytes())
                stamp=json.loads((f.parent/'serial.json').read_bytes())
                if (v['candidate']!='1.3.19 R4' or v['arch']!=cpu or v['release'] or not v['signatures_pending']
                    or v['physical_arm64']!='pending' or any(v[k]!=pv[k] for k in ('policy','source_index','source_cms'))):
                    raise ValueError('R4 chain')
                dest=f
                if phase=='kit':
                    dest=f.parent/'Verified-results.md'
                    if len(r4)!=8 or hashlib.sha256(dest.read_bytes()).hexdigest()!=v['report']:raise ValueError('R4 kit')
                elif phase=='make':
                    if hashlib.sha256((f.parent/'assembly.log').read_bytes()).hexdigest()!=v['assembly']:raise ValueError('R4 build')
                elif (v['build']!=r4['make',cpu] or (phase=='boot' and not v['old_refused'])
                      or (phase=='trial' and set(v['valid'])!={'A','B'})
                      or (phase=='fault' and set(v['refused'])!={'damaged','wrong','missing','short'})):
                    raise ValueError('R4 tests')
                r4[phase,cpu]=f.parent.name
                times.append(dt)
                spans.append((stamp['start'],dt))
                lbl={'amd64':'x86-64','arm64':'ARM64','both':'Both'}[cpu]
                space=f" · ZUNOBOOT {v['used']}/{v['capacity']} blocks" if phase=='make' else ''
                lines.append(f'- [{lbl}]({dest.as_uri()}) · {title}{space}.')
        spans.sort()
        if any(a[1]>=b[0] for a,b in zip(spans,spans[1:])):raise ValueError('R4 overlap')
        preflight=[f'**CORE-06 · R4 preparation · {len(r4)}/9 stages**','',*lines,'',
                   'Pre-signing checks used unsigned QEMU installers. Signed testing is tracked separately.','',*preflight]
    signed4=receipt('slotr4auth','both')
    if signed4:
        hand=json.loads(receipt('slotr4kit','both')[1].read_bytes())
        chain={}
        serial4=[]
        lines=[]
        for phase,title in [('auth','Rescue signatures verified, swapped and altered pins refused'),('seal','Sealed rescue verified in guest'),
                            ('clean','Blank installation, binding and two A boots'),('picker','Desktop update, confirmed B and saved notes'),
                            ('integrity','Four pre-mount fault checks'),('revert','Rollback, both root hashes and saved notes'),
                            ('review','Evidence review')]:
            for cpu in (['both'] if phase in ('auth','review') else ['arm64','amd64']):
                item=receipt('slotr4'+phase,cpu)
                if not item:continue
                dt,f=item
                v=json.loads(f.read_bytes())
                if (v['request']!=hand['request'] or v['kit']!=hand['checksums'] or v['arch']!=cpu or v['release']
                    or v['candidate']!=hand['candidate'] or v['physical_arm64']!='pending'
                    or any(v[k]!=hand[k] for k in ('source_index','source_cms','policy'))):
                    raise ValueError('R4 signing identity')
                if phase=='auth':
                    for c in ('amd64','arm64'):
                        a=v['pair'][c]
                        if not (a['pin']==hand['architectures'][c]['pin'] and a['cross_refused'] and a['altered_refused']):
                            raise ValueError('R4 rescue controls')
                elif phase=='review':
                    f=f.parent/'Verified-results.md'
                    if len(chain)!=11 or hashlib.sha256(f.read_bytes()).hexdigest()!=v['report']:raise ValueError('R4 review')
                else:
                    a=chain['auth','both']['pair'][cpu]
                    if phase=='seal':
                        if v['signer']!=a or hashlib.sha256((f.parent/'seal.log').read_bytes()).hexdigest()!=v['log']:raise ValueError('R4 seal')
                    elif v['signature']!=a['signature'] or v['rescue']!=chain['seal',cpu]['sealed']['sha256']:
                        raise ValueError('R4 sealed input')
                    elif phase=='integrity':
                        if set(v['refused'])!={'damaged','wrong','missing','short'}:raise ValueError('R4 integrity')
                    elif not v['verified_boots'] or v['desktop']!=('1.3.19 B' if phase=='picker' else '1.3.10 A'):
                        raise ValueError('R4 boot checks')
                serial4.append((json.loads((f.parent/'serial.json').read_bytes())['start'],dt))
                times.append(dt)
                chain[phase,cpu]=v
                lbl={'both':'Both','arm64':'ARM64','amd64':'x86-64'}[cpu]
                lines.append(f'- [{lbl}]({f.as_uri()}) · {title}.')
        serial4.sort()
        if any(a[1]>=b[0] for a,b in zip(serial4,serial4[1:])):raise ValueError('R4 signed overlap')
        preflight=[f'**CORE-06 · Signed R4 install, integrity, update and rollback · {len(chain)}/12 stages**','',*lines,'',
                   'Rescue template signatures and the existing signed update have separate coverage. Physical ARM64 pending. Beta on hold.','',*preflight]
    if signed4 and ('review','both') in chain:
        recovery4={}
        recovery_lines=[]
        spans=[]
        for phase,title in [('back','Failed B, automatic A recovery and saved notes'),('auto','Recovery audit'),
                            ('retry','Picker retry, B confirmation and two cold boots'),('retryaudit','Retry audit')]:
            for cpu in (['both'] if phase in ('auto','retryaudit') else ['arm64','amd64']):
                item=receipt('slotr4'+phase,cpu)
                if not item:continue
                dt,f=item
                v=json.loads(f.read_bytes())
                serial=json.loads((f.parent/'serial.json').read_bytes())
                previous=chain['review','both']
                if (any(v[k]!=previous[k] for k in ('request','kit','candidate','policy','source_index','source_cms'))
                    or v['arch']!=cpu or v['release'] or v['physical_arm64']!='pending' or serial['start']<=serial4[-1][1]):
                    raise ValueError('R4 recovery identity')
                dest=f
                if cpu=='both':
                    stage='back' if phase=='auto' else 'retry'
                    dest=f.parent/'Verified-results.md'
                    if (v['jobs']!={c:recovery4[stage,c][0] for c in ('arm64','amd64')}
                        or hashlib.sha256(dest.read_bytes()).hexdigest()!=v['report']
                        or hashlib.sha256((f.parent/'audit.json').read_bytes()).hexdigest()!=v['audit']):
                        raise ValueError('R4 recovery audit')
                else:
                    pick=chain['picker',cpu]
                    roots=dict(A=pick['initial_A'],B=pick['confirmed_B'])
                    if any(v[k]!=pick[k] for k in ('signature','manifest','bundle','rescue','seal','binding','notes')):
                        raise ValueError('R4 recovery lineage')
                    if phase=='back':
                        if (v['original']!=roots or v['recovered']!=roots or v['reviewed']!=previous['audit']
                            or v['staged_stamp']!=pick['staged'] or v['picker_refusals']!=2
                            or v['verified_boots']!={'fallback':'BA','cold-boot':'A','files-A':'A'}):
                            raise ValueError('R4 rollback')
                    elif (v['parent']!=recovery4['back',cpu][0] or v['roots']!=roots
                          or v['rollback_audit']!=recovery4['auto','both'][1]['audit']
                          or v['verified_boots']!={'retry':'A','retry-B':'B','ordinary-1':'B','ordinary-2':'B'}):
                        raise ValueError('R4 picker retry')
                recovery4[phase,cpu]=(f.parent.name,v)
                times.append(dt)
                spans.append((serial['start'],dt))
                lbl={'both':'Both','arm64':'ARM64','amd64':'x86-64'}[cpu]
                recovery_lines.append(f'- [{lbl}]({dest.as_uri()}) · {title}.')
        spans.sort()
        if any(a[1]>=b[0] for a,b in zip(spans,spans[1:])):raise ValueError('R4 recovery overlap')
        if recovery4:
            preflight=[f'**CORE-06 · R4 automatic rollback and desktop retry · {len(recovery4)}/6 stages**','',
                       *recovery_lines,'','QEMU only. Signed rescue templates and signed 1.3.19 updates. Physical ARM64 and Beta admission remain pending.','',*preflight]
    package4=receipt('slotr4freeze','both')
    if package4:
        if not signed4 or ('review','both') not in chain or len(recovery4)!=6:
            raise ValueError('R4 package prerequisites')
        frozen4=json.loads(package4[1].read_bytes())
        if frozen4['audits']!={'review':chain['review','both']['audit'],'auto':recovery4['auto','both'][1]['audit'],
                               'retryaudit':recovery4['retryaudit','both'][1]['audit']}:
            raise ValueError('R4 audit anchors')
        pkgrows=[]
        covered=set()
        timeline=[]
        selection=[]
        for phase,cpu,title in [('freeze','both','Private package and index assembled'),
                ('check','arm64','ARM64 QEMU readback and two filesystem checks'),
                ('check','amd64','x86-64 QEMU readback and two filesystem checks'),
                ('indexkit','both','Offline signing kit and signer refusal checks')]:
            item=receipt('slotr4'+phase,cpu)
            if not item:continue
            dt,f=item
            v=json.loads(f.read_bytes())
            ser=json.loads((f.parent/'serial.json').read_bytes())
            if (v['candidate']!='managed-alpha-1-3-19-qemu-r4' or v['arch']!=cpu or v['physical_arm64']!='pending'
                or v['cms']!='pending' or v['release'] or v['request']!=hand['request'] or v['parent_index']!=hand['source_index']
                or v['parent_cms']!=hand['source_cms'] or v['index']!=frozen4['index'] or v['checksums']!=frozen4['checksums']
                or ser['start']<=spans[-1][1] or (timeline and ser['start']<=timeline[-1])):
                raise ValueError('R4 package chain')
            dest=f
            if phase=='check':
                if (v['source']!=selection[0] or v['phase']!='preflight' or not v['artifact_readback']
                    or v['ext4']!=['C2ROOT','C2PAYLOAD'] or v['serial_sha256']!=hashlib.sha256((f.parent/(cpu+'.serial.log')).read_bytes()).hexdigest()):
                    raise ValueError('R4 QEMU verification')
                covered.update(v['checked'])
            if phase=='indexkit':
                dest=f.parent/'Verified-results.md'
                if (len(selection)!=3 or v['jobs']!=selection or covered!=set(frozen4['stamps'])-{'SHA256SUMS'}
                    or any(hashlib.sha256((f.parent/name).read_bytes()).hexdigest()!=v[key] for key,name in
                           [('report',dest.name),('dry_run','dry-run.json'),('evidence','evidence.sha256')])
                    or hashlib.sha256((Path(v['path'])/'SHA256SUMS').read_bytes()).hexdigest()!=v['kit_manifest']):
                    raise ValueError('R4 index kit')
            times.append(dt)
            timeline.append(dt)
            selection.append(f.parent.name)
            pkgrows.append(f'- [{title}]({dest.as_uri()})')
        preflight=[f'**CORE-06 · R4 package and release index · {len(pkgrows)}/4 stages**','',*pkgrows,'',
                   f"Release index SHA-256 `{frozen4['index']}`",'',
                   'Private Managed Alpha. These records cover the package before index signing.','',*preflight]
    index4=[]
    if package4 and len(selection)==4:
        guests={}
        for phase,cpu,title in [('replay','both','R4 signature verified on host and R3 signature refused for R4'),
                ('cms','arm64','ARM64 QEMU accepted the original and refused the altered copy'),
                ('cms','amd64','x86-64 QEMU accepted the original and refused the altered copy'),
                ('cmsaudit','both','Audit of both transcripts and all eight files')]:
            item=receipt('slotr4'+phase,cpu)
            if not item:break
            dt,f=item
            v=json.loads(f.read_bytes())
            ser=json.loads((f.parent/'serial.json').read_bytes())
            if (ser['start']<=timeline[-1] or v['index']!=frozen4['index'] or v['candidate']!=frozen4['candidate']
                or v['arch']!=cpu or v['release'] or v['physical_arm64']!='pending'):
                raise ValueError('R4 signed index identity')
            dest=f
            if phase=='replay':
                cms4=v['cms']
                if (not re.fullmatch('[0-9a-f]{64}',cms4) or not v['accepted'] or not v['old_signature_refused']
                    or not v['original_accepted'] or v['prior_cms']!=frozen4['parent_cms'] or v['prior_index']!=frozen4['parent_index']):
                    raise ValueError('R4 host control')
            elif phase=='cms':
                if (v['cms']!=cms4 or v['phase']!='signed' or v['checksums']!=frozen4['checksums']
                    or not v['accepted'] or not v['altered_refused'] or v['altered_index']==v['index']
                    or v['reason']!='CMS_verify:content verify error' or len(set(v['guest_checked']))!=6
                    or v['serial_sha256']!=hashlib.sha256((f.parent/(cpu+'.serial.log')).read_bytes()).hexdigest()):
                    raise ValueError('R4 guest verification')
                guests[cpu]=f.parent.name
                if cpu=='arm64':altered4=v['altered_index']
                elif v['altered_index']!=altered4:raise ValueError('changed guest copy')
            else:
                dest=f.parent/'Verified-results.md'
                if (v['coverage']!=8 or v['jobs']!=guests or v['cms']!=cms4 or v['altered_index']!=altered4
                    or any(hashlib.sha256((f.parent/name).read_bytes()).hexdigest()!=v[key] for key,name in
                        [('report',dest.name),('audit','audit.json'),('evidence','evidence.sha256')])):
                    raise ValueError('R4 signed audit')
            index4.append(f'- [{title}]({dest.as_uri()})')
            times.append(dt)
            timeline.append(dt)
        if index4:
            preflight=[f'**CORE-06 · R4 signed release index · {len(index4)}/4 stages**','',*index4,'',
                       f'Public CMS SHA-256 `{cms4}`','',
                       'Signed-package clean installation and physical ARM64 testing remain pending. Beta remains on hold.','',*preflight]
    rehearsal4=receipt('slotr4cmsaudit','both')
    if rehearsal4 and len(index4)==4:
        cutoff=rehearsal4[0]
        signed_runs={}
        install_rows=[]
        for stage,title,desktop in [('clean','Fresh A, recovery record and both previews','1.3.10 A'),
                                     ('picker','Signed picker update, B confirmation and both previews','1.3.19 B'),
                                     ('revert','Operator rollback, picker cancel and both previews','1.3.10 A')]:
            for cpu,label in [('arm64','ARM64'),('amd64','x86-64')]:
                item=receipt('slotr4live'+stage,cpu)
                if not item:continue
                dt,f=item
                rec=json.loads(f.read_bytes())
                run=json.loads((f.parent/'serial.json').read_bytes())
                if (run['start']<=cutoff or rec['index']!=frozen4['index'] or rec['cms']!=cms4
                        or rec['arch']!=cpu or rec['candidate']!=frozen4['candidate'] or rec['desktop']!=desktop
                        or rec['release'] or rec['physical_arm64']!='pending' or not rec['transcripts']
                        or not re.fullmatch('[a-f0-9]{64}',rec['binding']) or set(rec['notes'])!={'maple.txt','willow.txt'}):
                    raise ValueError('R4 signed install receipt')
                if (len(rec['verified_boots'])!=(2 if stage=='clean' else 3)
                        or any(rec['transcripts'].get(cpu+'/'+n)!=h for n,h in rec['verified_boots'].items())):
                    raise ValueError('R4 verified boot transcripts')
                if stage=='clean':
                    if not rec['fresh'] or rec['fsck_passes']!=[5,5] or rec['export_bytes']!=9332326400:
                        raise ValueError('R4 installation checks')
                else:
                    parent,proof=signed_runs[cpu,'clean' if stage=='picker' else 'picker']
                    if rec['parent']!=parent or any(proof[k]!=rec[k] for k in ('binding','rescue','signature','notes','update_sha256')):
                        raise ValueError('R4 chain')
                    if stage=='picker' and (rec['initial_A']!=proof['initial_A'] or rec['bundle']!=rec['update_sha256']):
                        raise ValueError('R4 picker')
                    if stage=='revert' and (not rec['picker_review_cancel'] or rec['restored_A']!=proof['initial_A']
                                             or rec['retained_B']!=proof['confirmed_B']):
                        raise ValueError('R4 rollback')
                signed_runs[cpu,stage]=f.parent.name,rec
                install_rows.append(f'- [{label} · {desktop}]({f.as_uri()}) · {title}.')
                times.append(dt)
                cutoff=dt
        if install_rows:
            preflight=[t for t in preflight if not t.startswith('Signed-package clean installation')]
            status='Combined evidence review pending.' if len(install_rows)==6 else 'Rehearsal in progress.'
            item=receipt('slotr4livesummary','both')
            if item:
                dt,f=item
                rec=json.loads(f.read_bytes())
                report=f.parent/'Verified-results.md'
                if (len(install_rows)!=6 or rec['index']!=frozen4['index'] or rec['cms']!=cms4
                        or hashlib.sha256((f.parent/'SHA256SUMS').read_bytes()).hexdigest()!=rec['checksums']
                        or rec['jobs']!=[j for j,_ in signed_runs.values()] or rec['release']
                        or rec['physical_arm64']!='pending' or json.loads((f.parent/'serial.json').read_bytes())['start']<=cutoff
                        or hashlib.sha256(report.read_bytes()).hexdigest()!=rec['report']):
                    raise ValueError('R4 rehearsal review')
                times.append(dt)
                status=f'[Combined evidence]({report.as_uri()}) · Both fresh installations passed operator rollback.'
            failed_install=base/'slotr4liveclean-amd64-1'
            if (failed_install/'serial.json').is_file() and json.loads((failed_install/'serial.json').read_bytes())['status']:
                status+=f" [First x86-64 attempt]({(failed_install/'amd64/install.log').as_uri()}) stopped at tune2fs before binding. Installer reliability remains open."
                probe4=receipt('slotr4liveprobe','amd64')
                if probe4:
                    finished,proof4=probe4
                    diag=json.loads(proof4.read_bytes())
                    if (diag['index']!=frozen4['index'] or diag['cms']!=cms4 or diag['failed']!=failed_install.name
                         or not all(diag[k] for k in ('source_unchanged','fsck_before_after','uuid_change_in_child'))
                         or hashlib.sha256((proof4.parent/'probe.log').read_bytes()).hexdigest()!=diag['transcript']):
                        raise ValueError('R4 UUID diagnostic')
                    times.append(finished)
                    status+=f" [Disposable copy]({proof4.as_uri()}) passed filesystem and UUID checks. Original cause unresolved."
            preflight=[f'**CORE-06 · Signed 1.3.19 R4 clean-install rehearsal · {len(install_rows)}/6 checks verified**','',
                       *install_rows,'',status+' Physical ARM64 remains pending. Beta remains on hold.','',*preflight]
    uuidrows=[]
    uuidjobs=[]
    if receipt('slotr4livesummary','both'):
        cutoff=receipt('slotr4livesummary','both')[0]
        for phase,cpu,title in [('base','amd64','x86-64 loop partition lookup failure reproduced'),
             ('compile','both','Offline builds and regression tests for staged UUID changes'),
             ('test','arm64','ARM64 QEMU UUID stress and fresh installation'),
             ('test','amd64','x86-64 QEMU UUID stress and fresh installation'),
             ('review','both','Evidence review')]:
            item=receipt('slotr4uuid'+phase,cpu)
            if not item:break
            dt,f=item
            rec=json.loads(f.read_bytes())
            if (rec['index']!=frozen4['index'] or rec['cms']!=cms4 or rec['arch']!=cpu or rec['candidate']!=frozen4['candidate']
                or rec['physical_arm64']!='pending' or rec['release'] or json.loads((f.parent/'serial.json').read_bytes())['start']<=cutoff):
                raise ValueError('R4 diagnostic provenance')
            dest=f
            if phase=='base':
                if rec['reproduced_at']!=6 or not rec['failures'] or hashlib.sha256((f.parent/'probe.log').read_bytes()).hexdigest()!=rec['log']:
                    raise ValueError('R4 reproduction')
            if phase=='compile':
                uuidtools=rec['tools']
                if not all(uuidtools[c]['tests']>=17 for c in ('amd64','arm64')):raise ValueError('installer tests')
            if phase=='test':
                if (rec['binary']!=uuidtools[cpu]['hash'] or rec['cycles']!=32 or not rec['fresh']
                    or not rec['binding'] or rec['desktop']!='1.3.10 A' or not rec['variant']):
                    raise ValueError('R4 disposable tests')
            if phase=='review':
                dest=f.parent/'Verified-results.md'
                if (not rec['variant'] or rec['jobs']!=uuidjobs
                    or any(hashlib.sha256((f.parent/name).read_bytes()).hexdigest()!=rec[k]
                           for k,name in [('report',dest.name),('audit','audit.json'),('evidence','evidence.sha256')])):
                    raise ValueError('R4 UUID review')
            cutoff=dt
            times.append(dt)
            uuidjobs.append(f.parent.name)
            uuidrows.append(f'- [{title}]({dest.as_uri()})')
        if uuidrows:
            result=['Both QEMU guests completed 32 UUID cycles, a fresh installation, recovery binding and cold file reopening. Signed replacement media remain pending.',''] if len(uuidrows)==5 else []
            preflight=[f'**CORE-06 · Boot UUID installer fix · {len(uuidrows)}/5 stages**','',*uuidrows,'',*result,
                       'The first patch failed ARM64 provisioning and is excluded. Engineering tests only. Signed R4 remains unchanged. Physical ARM64 pending.','',*preflight]
    stages5=[]
    if len(uuidrows)==5:
        review5=rec['audit']
        facts5={}
        jobs5=[]
        for stage,cpu,title in [('make','arm64','ARM64 rescue image rebuilt'),('make','amd64','x86-64 rescue image rebuilt'),
            ('install','arm64','ARM64 QEMU fresh install, binding and cold boot'),('install','amd64','x86-64 QEMU fresh install, binding and cold boot'),
            ('freeze','both','R5 package and index prepared'),('check','arm64','ARM64 QEMU package readback'),
            ('check','amd64','x86-64 QEMU package readback'),('indexkit','both','Offline signing kit and evidence review')]:
            item=receipt('slotr5'+stage,cpu)
            if not item:break
            dt,f=item
            v=json.loads(f.read_bytes())
            def pinned(name,field):
                return hashlib.sha256((f.parent/name).read_bytes()).hexdigest()==v[field]
            if (v['candidate']!='managed-alpha-1-3-19-qemu-r5' or v['arch']!=cpu or v['review']!=review5
                    or v['cms']!='pending' or v['release'] or v['physical_arm64']!='pending'
                    or v['parent_index']!=frozen4['index'] or v['parent_cms']!=cms4
                    or json.loads((f.parent/'serial.json').read_bytes())['start']<=cutoff):
                raise ValueError('R5 identity or sequence')
            dest=f
            if stage=='make':
                if (v['binary']!=uuidtools[cpu]['hash'] or not pinned('assembly.log','assembly')
                    or any(v['media'][k]!=v['original'][k] for k in ('before_root','after_root','bytes'))
                    or v['media']['root']==v['original']['root'] or v['filesystems']!=['C2ROOT','C2PAYLOAD']):
                    raise ValueError('R5 media bounds')
            elif stage=='install':
                if (v['image']!=facts5['make',cpu]['media']['sha256'] or v['binary']!=uuidtools[cpu]['hash']
                    or not v['binding'] or v['desktop']!='1.3.10 A' or set(v['notes'])!={'maple.txt','willow.txt'}
                    or not pinned(cpu+'/install.log','install') or not v['uuid_verified']):
                    raise ValueError('R5 native installation')
            elif stage=='freeze':
                if v['jobs']!=jobs5 or len(v['stamps'])!=10:raise ValueError('R5 inventory')
            else:
                if any(v[k]!=facts5['freeze','both'][k] for k in ('index','checksums')):raise ValueError('R5 index identity')
                if stage=='check':
                    if not v['artifact_readback'] or not pinned(cpu+'.serial.log','serial_sha256') or v['ext4']!=['C2ROOT','C2PAYLOAD']:raise ValueError('R5 guest readback')
                else:
                    dest=f.parent/'Verified-results.md'
                    if (v['jobs']!=jobs5 or not pinned(dest.name,'report') or not pinned('evidence.sha256','evidence')
                        or not pinned('dry-run.json','dry_run') or hashlib.sha256((Path(v['path'])/'SHA256SUMS').read_bytes()).hexdigest()!=v['kit_manifest']):
                        raise ValueError('R5 handoff')
            cutoff=dt
            times.append(dt)
            facts5[stage,cpu]=v
            jobs5.append(f.parent.name)
            stages5.append(f'- [{title}]({dest.as_uri()})')
        if stages5:
            remaining5='Verification of the offline R5 signature remains pending.' if len(stages5)==8 else 'Package qualification and offline signing remain pending.'
            preflight=[f'**CORE-06 · 1.3.19 R5 rescue build and signing preparation · {len(stages5)}/8 stages**','',*stages5,'',
                       remaining5+' Physical ARM64 remains pending. Private Managed Alpha only.','',*preflight]
    index5=[]
    if len(stages5)==8:
        frozen5=facts5['freeze','both']
        timeline=[cutoff]
        guests={}
        for phase,cpu,title in [('replay','both','R5 signature verified on host and R4 signature refused for R5'),
                ('cms','arm64','ARM64 QEMU accepted the original and refused the altered copy'),
                ('cms','amd64','x86-64 QEMU accepted the original and refused the altered copy'),
                ('cmsaudit','both','Audit of both transcripts and all eight files')]:
            item=receipt('slotr5'+phase,cpu)
            if not item:break
            dt,f=item
            v=json.loads(f.read_bytes())
            ser=json.loads((f.parent/'serial.json').read_bytes())
            if (ser['start']<=timeline[-1] or v['index']!=frozen5['index'] or v['candidate']!=frozen5['candidate']
                or v['arch']!=cpu or v['release'] or v['physical_arm64']!='pending'):
                raise ValueError('R5 signed index identity')
            dest=f
            if phase=='replay':
                cms5=v['cms']
                if (not re.fullmatch('[0-9a-f]{64}',cms5) or not v['accepted'] or not v['old_signature_refused']
                    or not v['original_accepted'] or v['prior_cms']!=frozen5['parent_cms'] or v['prior_index']!=frozen5['parent_index']):
                    raise ValueError('R5 host control')
            elif phase=='cms':
                if (v['cms']!=cms5 or v['phase']!='signed' or v['checksums']!=frozen5['checksums']
                    or not v['accepted'] or not v['altered_refused'] or v['altered_index']==v['index']
                    or v['reason']!='CMS_verify:content verify error' or len(set(v['guest_checked']))!=6
                    or v['serial_sha256']!=hashlib.sha256((f.parent/(cpu+'.serial.log')).read_bytes()).hexdigest()):
                    raise ValueError('R5 guest verification')
                guests[cpu]=f.parent.name
                if cpu=='arm64':altered5=v['altered_index']
                elif v['altered_index']!=altered5:raise ValueError('changed guest copy')
            else:
                dest=f.parent/'Verified-results.md'
                if (v['coverage']!=8 or v['jobs']!=guests or v['cms']!=cms5 or v['altered_index']!=altered5
                    or any(hashlib.sha256((f.parent/name).read_bytes()).hexdigest()!=v[key] for key,name in
                        [('report',dest.name),('audit','audit.json'),('evidence','evidence.sha256')])):
                    raise ValueError('R5 signed audit')
            index5.append(f'- [{title}]({dest.as_uri()})')
            times.append(dt)
            timeline.append(dt)
        if index5:
            preflight=[line.replace('Verification of the offline R5 signature remains pending.', 'The signed index checks are tracked above.') for line in preflight]
            next5=['ARM64 and x86-64 guest verification pending.', 'x86-64 guest verification pending.', 'Combined audit pending.', 'Signed-package clean installation pending.'][len(index5)-1]
            preflight=[f'**CORE-06 · R5 signed release index · {len(index5)}/4 stages**','',*index5,'',
                       f'Public CMS SHA-256 `{cms5}`','',
                       next5+' Physical ARM64 testing remains pending. Beta remains on hold.','',*preflight]
        else:
            control=base/'slotr5control-both-1/control.json'
            if control.is_file() and (control.parent/'serial.json').is_file():
                v=json.loads(control.read_bytes())
                ser=json.loads((control.parent/'serial.json').read_bytes())
                if (ser['task']==control.parent.name and not ser['status'] and ser['samples']>0 and not ser['collisions']
                    and ser['start']>cutoff and v['index']==frozen5['index'] and v['prior_index']==frozen5['parent_index']
                    and v['prior_cms']==frozen5['parent_cms'] and v['r4_on_r4']=='accepted' and v['r4_on_r5']=='refused'
                    and all(hashlib.sha256((control.parent/k).read_bytes()).hexdigest()==v['logs'][k] for k in ('R4.log','R5.log'))
                    and b'CMS Verification successful' in (control.parent/'R4.log').read_bytes()
                    and b'CMS_verify:content verify error' in (control.parent/'R5.log').read_bytes()):
                    times.append(ser['end'])
                    preflight=[f'[Host control]({control.as_uri()}) — The R4 signature verified R4 and was refused for R5. This check does not authenticate R5.','',*preflight]
            search=base/'slotr5locate-both-1/search.json'
            if search.is_file() and (search.parent/'serial.json').is_file():
                found=json.loads(search.read_bytes())
                status=json.loads((search.parent/'serial.json').read_bytes())
                if (status['status']==0 and status['samples'] and not status['collisions'] and found['index']==frozen5['index']
                    and not found['matches'] and not found['present']):
                    times.append(status['end'])
                    preflight=[f"[HD2 search]({search.as_uri()}) — None of the {len(found['files'])} public CMS files checked verified R5 at {status['end'][:16].replace('T',' ')} IST.",'',*preflight]
            controls5=[]
            for cpu,name in [('arm64','ARM64'),('amd64','x86-64')]:
                item=receipt('slotr5negative',cpu)
                if not item:break
                dt,path=item
                record=json.loads(path.read_bytes())
                log=path.parent/(cpu+'.serial.log')
                if (record['arch']!=cpu or record['index']!=frozen5['index'] or record['prior_cms']!=frozen5['parent_cms']
                    or record['r5_signature_verified'] or record['phase']!='preflight'
                    or hashlib.sha256(log.read_bytes()).hexdigest()!=record['serial_sha256']
                    or len(record['artifacts'])!=6 or not all(t in record['controls'] for t in
                        ['CONTROL_R5_MISSING_REFUSED','CONTROL_R5_R4_SIGNATURE_REFUSED','CONTROL_R4_VALID','CONTROL_R4_ALTERED_REFUSED'])):
                    raise ValueError('R5 negative controls')
                times.append(dt)
                controls5.append(f'[{name}]({path.as_uri()})')
            if controls5:
                preflight=[f"**Separate QEMU controls · {len(controls5)}/2** — "+' and '.join(controls5)+
                    ' rejected missing and previous signatures on R5. The valid and altered pair used R4 only. Signed R5 acceptance is still pending.','',*preflight]
            recheck=base/'R5-public-signature-recheck-01/Results.md'
            if len(controls5)==2 and recheck.is_file() and hashlib.sha256(recheck.read_bytes()).hexdigest()=='af87cbb4e915be1101e8f48cd4322d621939a1237f114d3743b2834afe779a4e':
                preflight=[f'[R5 recheck and recovery status]({recheck.as_uri()}) — Earlier signature and recovery checks. The USB backup was rechecked separately.','',*preflight]
            backup_review=base.parent/'production-backup-recheck-1319-r5-01'
            usb=backup_review/'USB-verification-165605.json'
            public=backup_review/'verified-public-receipt.json'
            if usb.is_file() and public.is_file():
                u=json.loads(usb.read_bytes())
                r=json.loads(public.read_bytes())
                if (u['sha256']==r['receipt']['backup_sha256']=='36018a89d9b36ffd3a77c3b9ec7f4b4ad964f5234ad2063d612e2b252230af9d'
                    and u['bytes']==92880 and u['volume']=='ZUNOEVID' and u['verified'] and u['second_read_matches']
                    and set(r['verified_enrolled_signatures'])=={'update','rescue','bootstrap'}):
                    times.append(u['time'])
                    summary=backup_review/'Results.md'
                    if summary.is_file() and hashlib.sha256(summary.read_bytes()).hexdigest()=='800b1287c77391f5e85f12edeb5b023360f066385b87bf9bef982ae810d2d61e':
                        times.append(json.loads((backup_review/'Lacie-4TB.json').read_bytes())['end'])
                        preflight=[f'[LaCie search and backup report]({summary.as_uri()}) — 2/2 drives searched. No recovery identity located. Current offline recovery and physical ARM64 remain pending.','',*preflight]
                    preflight=[f'**A3.3 · [Encrypted backup verified]({usb.as_uri()})** — Two reads on ZUNOEVID matched the commissioned digest. The [three signed proofs]({public.as_uri()}) authenticated the prior recovery receipt. Current private recovery identity unverified.','',*preflight]
            preflight=['**CORE-06 · R5 signed release index · 0/4 stages**','',
                       'Awaiting the public CMS on HD2. The next checks are host verification, ARM64 QEMU, x86-64 QEMU and transcript review. Physical ARM64 remains pending.','',*preflight]
    from r6.progress import render as r6_progress
    preparation6,dates6=r6_progress(base)
    times.extend(dates6)
    preflight=preparation6+preflight
    stats=' · '.join(f'{k} {done[k]}/{total[k]}' for k in sorted(total))
    return '\n'.join([start,'## Current progress','',
        f"**CORE-06 · Signed update, trust and rollback** — In progress · Managed Alpha 1.3.19 {"R6 enrollment preparation" if preparation6 else "R5 signature checks" if len(stages5)==8 else "R5 rescue preparation" if stages5 else "R4 installer diagnosis" if uuidrows else "R4 clean installation" if rehearsal4 and len(index4)==4 and install_rows else "R4 signature checks" if index4 else "R4 package" if package4 else "R4 signed checks" if signed4 else "R4 preparation" if probe else "R3 verification" if trials else "R3 preparation" if preflight else "R2"} · {max(times)[:16].replace('T',' ')} IST",'',
        *preflight,
        f'**1.3.19 R2 rescue rebuild · {n}/{len(rebuild)} stages complete.** R2 signed-index checks · {len(signed)}/2 QEMU targets. {signing_status} Signed R2 clean-install rehearsal · {len(verified)}/6 checks. Automatic rollback and retry · {len(recovery)}/4 checks. Encrypted disk and offline file recovery · {len(personal)}/4 checks. Physical ARM64 remains pending.','',
        f'R2 refusal and interrupted update checks · {len(controls)}/4.','',*memory,*failures,*decision,
        '| R2 engineering validation | x86-64 | ARM64 |','|---|---|---|',*rebuild_rows,'',
        '### 1.3.19 R1 signed baseline','',
        f'**{follow}/{len(remaining)} additional CORE-06 stages complete.** {baseline_status}','',
        '| Release checks | x86-64 | ARM64 |','|---|---|---|',*rows[len(stages):],'',*issue,
        f'**{completed}/{len(stages)} earlier candidate stages complete.** A stage counts once both QEMU targets pass. The kit, signature and evidence reviews cover both targets together. Links open private records on Macintosh HD2.','',
        '| 1.3.19 engineering stage | x86-64 | ARM64 |','|---|---|---|',*rows[:len(stages)],'',
        f'**Roadmap acceptance** — {sum(done.values())}/{len(items)} primary items checked · {sum(x!=" " for x in checks)}/{len(checks)} checklist entries checked, including primary items.  ',
        stats,'',
        'The supplied v1.1 records backlog approval. The checklist tracks acceptance of individual items. Earlier engineering work and individual test results are recorded separately. The candidate stage count applies only to this update.','',
        '**Beta on hold.** See the release checks above for outstanding evidence. Formal acceptance requires independent review. Kernel stability (CORE-01) and independent Alpha feedback remain open. Physical ARM64 testing is pending.','',end])
def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--write',action='store_true')
    args=parser.parse_args()
    original=road.read_bytes()
    text=original.decode()
    block=render(text)
    if start in text:
        if text.count(start)!=1 or text.count(end)!=1:raise ValueError('progress block')
        before,after=text.split(start)
        old,after=after.split(end)
        if old.count('[Pass]')>block.count('[Pass]'):raise ValueError('Evidence regression')
        new=before+block+after
    else:
        marker='## 1. Purpose and strategic decisions'
        if text.count(marker)!=1 or end in text:raise ValueError('roadmap structure')
        new=text.replace(marker,block+'\n\n'+marker)
    if args.write and new!=text:
        with tempfile.NamedTemporaryFile(dir=road.parent,delete=False) as f:
            f.write(new.encode())
            os.fchmod(f.fileno(),road.stat().st_mode&0o777)
        if original!=road.read_bytes():raise ValueError('Concurrent edit')
        os.replace(f.name,road)
    print(block.splitlines()[5],block.splitlines()[7])
if __name__=='__main__':main()
