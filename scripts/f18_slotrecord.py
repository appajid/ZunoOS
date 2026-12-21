"""Private recovery and signed-update evidence. No new release or admission decision."""
from f18_slotupdate import *
from f18_vm import strict_fsck
def main():
    inv,assets=inputs()
    blobs=proofs()
    ledger=[]
    details={}
    table=[]
    jobs=[good('slotsign','both')]
    for cpu in arches:
        install,live,rollback=[good(s,cpu) for s in ('slotupdate','slotlive','slotrestore')]
        jobs.extend([install,live,rollback])
        update,check,restored=[read(p/'verified.json') for p in (install,live,rollback)]
        bundle,record=get_bundle(cpu)
        need(record==update['record'] and digest(blobs[cpu])==record['cms'] and
             digest((kit/(cpu+'-update-manifest.raucm')).read_bytes())==record['manifest'],'bundle and signature')
        p=install/cpu/'install/boot.log'
        text=trace(p,['GRUB_SELECT slot=B','HEALTHY slot=B version=1.3.16','LOGIN_ACTIVE','ZUNO_UPDATE_UI SUBMITTED',
            'INSTALL_WORKER_BEGIN active=B','ZUNO_TRUST VERIFIED manifest_sha256='+record['manifest']+' payload_verity=1',
            'INSTALL_WORKER_COMPLETE verified_exit=0','ZUNO_UPDATE_UI READY','reboot: Power down'])
        need(sha(p)==update['log'] and text.count('ZUNO_UPDATE_UI SUBMITTED')==1,'installation')
        need(check['installed'] and check['parent']==str(scratch/install.name/cpu/'install.qcow2') and
             check['root']==record['root']==update['A']['prefix_sha256'] and update['B']['prefix_sha256']==inv[cpu]['root_sha256'],'signed chain')
        need([r['case'] for r in check['boots']]==['trial','cold','load','fallback'],'all controls')
        for row in check['boots']:
            label=row['case']
            log=live/cpu/label/'boot.log'
            t=log.read_text(errors='replace')
            failure=label=='fallback'
            need(row['log']==sha(log) and row['mark']>row['frame'] and 'LOGIN_ACTIVE' in t and 'reboot: Power down' in t and
                 t.count('CONFIRM_MARKED slot=')==1 and not re.search('Kernel panic|Oops:|I/O error|File system check failed|oom-kill|CONFIRM_RETRY',t),label)
            need(re.findall('GRUB_SELECT slot=([AB])',t)==(['A','B'] if failure else ['A']),'slot order')
            if failure:
                need('HEALTH_FAILED slot=A version=1.3.19' in t and 'CONFIRM_MARKED slot=A' not in t and
                     'HEALTHY slot=B version=1.3.16' in t and t.count('reboot: Restarting system')==1,'automatic recovery')
            else:
                need('HEALTHY slot=A version=1.3.19' in t and 'CONFIRM_MARKED slot=A' in t and 'HEALTH_FAILED' not in t,'health')
        trial,cold,load,_=check['boots']
        need(len(load['workers'])==3 and min(c/t for t,c in load['workers'])>.65 and load['ready']-load['start']>=16.9 and
             load['frame']<load['ready']<=load['mark']<load['stop'],'controlled load')
        r=rollback/cpu
        for item,rel in [('instrument','operator/instrument.log'),('control','operator/control.log'),('desktop','restored/boot.log')]:
            need(sha(r/rel)==restored[item],rel)
        strict_fsck(trace(r/'operator/instrument.log',['ZUNO_RESCUE_FS VERIFIED device=/dev/vda3 passes=5','ZUNO_RESCUE_READY arch='+cpu]),'C2ROOT')
        trace(r/'operator/control.log',['HEALTHY slot=A version=1.3.19','GRUB_ORIGINAL_RESTORED','ORDER=B A','reboot: Power down'])
        boot(r/'restored','B','1.3.16',['ZUNO_UPDATE_UI FILES count=1']*2)
        need(restored['review_cancel'] and all(restored[k]==update[k] for k in ('A','B')),'preserved roots')
        details[cpu]=dict(install=update,signed_trials=check,operator_recovery=restored)
        caption='x86-64' if cpu=='amd64' else 'ARM64'
        table.append(f"| {caption} | {trial['mark']-trial['frame']:.3f} | {cold['mark']-cold['frame']:.3f} | {load['ready']-load['start']:.3f} | {load['mark']-load['ready']:.3f} | B | B |")
    ledger=sorted([read(p) for p in out.parent.glob('slot*-*-*/serial.json')],key=lambda s:s['start'])
    need(all(a['end']<=b['start'] for a,b in zip(ledger,ledger[1:])),'serialization')
    need(all(not s['collisions'] for s in ledger),'possible interference needs review')
    excluded=[s['task'] for s in ledger if s['status']!=0]
    notes=''
    if excluded:
        notes=(scripts/'slot-1319-attempts.md').read_text()
        need(all(t in notes for t in excluded),'document all attempts')
    write(out/'signed-results.json',dict(roadmap='CORE-06',date=datetime.datetime.now().astimezone().isoformat(),index=ipin,cms=cpin,
          signing_request=request,enrolled_leaf=leaf,guests=details,queue=ledger,excluded=excluded))
    rows='\n'.join(table)
    report=f"""# ZunoOS 1.3.19 · Signed update and recovery

**CORE-06 · Managed Alpha · QEMU only**  
Both architectures passed the signed update, first boot, cold boot, delayed startup under load, automatic fallback and operator rollback. The eight stages tracked for this candidate are one engineering test sequence. CORE-06 remains open and Beta stays on hold.

## Verification

The host verified both embedded CMS signatures against the enrolled update leaf with its CA and checked revocation. The returned bytes matched the pinned offline request. Replacing the version inside each CMS invalidated it. The updater in each guest verified its own signed manifest and payload integrity. The previous 1.3.16 revision 2 release index authenticates the starting installation only. The new signatures cover two updates, without a new release index or installer.

Each test started from a disposable overlay of the previously confirmed B installation. The desktop picker staged 1.3.19 in A. The host read back both partitions and checked the installed A payload against its signed digest and all of B against the original. After cold boot and operator rollback the full A and B partitions matched their post-install hashes.

| Target | First frame to mark | Cold frame to mark | Delayed RAUC startup | Ready to mark | Failed A | Operator rollback |
|---|---:|---:|---:|---:|---|---|
{rows}

All timings are seconds on the guest monotonic clock. The first, cold and delayed trials used four vCPUs and 4 GiB. The delayed trial held service startup for 17 seconds with three CPU workers. Each signed A trial confirmed on the first call. Single observations cannot establish general performance. In separate overlays, masking the desktop caused A to fail health and B to recover automatically without an A confirmation. The operator test used the signed R2 rescue environment to prepare a temporary serial control on a separate child, restored GRUB and selected B through RAUC. Normal B login and picker review and cancellation succeeded. No private signing key was needed.

## Limits

No monitored overlap between QEMU jobs, image audits or hashing. The shared lock and process samples cannot rule out every short external activity. This was an upgrade from an existing B installation. A new signed release index, blank-disk rehearsal, broader refusal, retry, interruption and data recovery tests remain open. Kernel stability, independent tester evidence and physical ARM64 remain pending. Nothing was published or deployed.

[Detailed measurements and queue](signed-results.json) · [Evidence hashes](SHA256SUMS) · [Pre-signing checks](../slotkit-both-1/Verified-results.md)
"""
    if notes:report+='\n## Excluded attempts\n\n'+notes
    write(out/'Verified-results.md',report)
    source_dir=out/'source'
    source_dir.mkdir()
    for n in ('queue','common','trial','desktop','vm','slotbuild','slotkit','slotboot','slotsign','slotupdate','slotlive','slotrestore','slotrecord'):
        p=scripts/('f18_'+n+'.py')
        shutil.copyfile(p,source_dir/p.name)
    for n in ('test-fresh-retention-ab.py','fresh-apps-ui.py','run-managed-alpha-qemu.py','roadmap_progress.py'):
        shutil.copyfile(scripts/n,source_dir/n)
    secrets=[v.encode() for row in read(scripts.parent/'config/c2-credentials.local.json').values() for v in row.values()]
    files=sorted(p for d in jobs+[out] for p in d.rglob('*') if p.is_file() and p!=out/'console.log')
    files+=[out.parent/'public-signatures'/(c+'-update.cms') for c in arches]
    for p in files:
        if p.suffix in ('.txt','.log','.json'):
            data=p.read_bytes()
            need(not any(s in data for s in secrets),'private data in '+str(p))
    write(out/'SHA256SUMS',''.join(sha(p)+'  '+os.path.relpath(p,out)+'\n' for p in files))
    subprocess.run(['shasum','-a','256','--quiet','-c','SHA256SUMS'],cwd=out,check=True)
    print('PASS',len(files),'evidence checksums')
if __name__=='__main__':main()
