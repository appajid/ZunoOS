"""Verify staged, private CORE-06 receipts. No signing or release promotion."""
from core06 import *
from datetime import datetime
need(arch=='both','dual-target review only')
p,inv,assets=frozen()
stages=runpy.run_path(str(scripts/'roadmap_progress.py'))['remaining']
ledger={}
failed=[]
samples=[]
proofs()
def collect(file):
    need(file.resolve()==file and file.is_file(),'evidence path')
    ledger[str(file.relative_to(other))]=sha(file)
def review(d):
    job=read(d/'serial.json')
    need(job['status']==0 and not job['collisions'] and job['task']==d.name and job['samples']>0,'queue')
    samples.append((job['start'],job['end'],d.name,job['samples']))
    for path in d.rglob('*'):
        if path.is_file() and path.suffix in ('.log','.txt','.json','.png','.md','.sh','.py'):collect(path)
receipts={}
for stage,label,shared in stages:
    row={}
    for cpu in (('both',) if shared else arches):
        files=[d for d in other.glob(stage+'-'+cpu+'-*') if (d/'serial.json').exists()]
        for d in files:
            meta=read(d/'serial.json')
            if meta['status'] or meta['collisions']:
                failed.append(dict(task=d.name,status=meta['status'],collisions=len(meta['collisions'])))
                collect(d/'serial.json')
                collect(d/'console.log')
                for log in d.rglob('*.log'):collect(log)
        if not files and stage=='slotcms':continue
        d=good(stage,cpu)
        review(d)
        f={'slotindex':'receipt.json','slotfreeze':'pending.json'}.get(stage,'verified.json')
        result=read(d/f)
        need(result.get('index',result.get('release_index'))==p['index'],d.name+' binding')
        row[cpu]=result
    receipts[stage]=row
diag=good('slotbind','arm64')
review(diag)
probe=read(diag/'diagnostic.json')
original=other/'slotblank-arm64-1/arm64/install.log'
collect(original)
need(sha(original)==probe['failed'],'binding incident')
comparisons={}
for cpu in arches:
    folder=good('slotprobe',cpu)
    review(folder)
    comparisons[cpu]=read(folder/'verified.json')
    need(comparisons[cpu]['comparison_passes']==30 and comparisons[cpu]['engineering_only'],'comparison')
review(good('slottool','both'))
for cpu in arches:
    clean=good('slotblank',cpu)
    resume=receipts['slotblank'][cpu]['reused_export']
    need(resume and not read(other/resume/'serial.json')['collisions'],'clean installer source')
    for log in ('prepare.log','install.log'):
        need(sha(clean/cpu/log)==sha(other/resume/cpu/log),'export logs')
    need('Images are identical.' in (clean/'console.log').read_text(),'copy readback')
    meta=read(other/resume/'serial.json')
    samples.append((meta['start'],meta['end'],resume+' (installation only)',meta['samples']))
for d in other.glob('slotbind-*/serial.json'):
    if read(d)['status']:
        collect(d)
        collect(d.parent/'recheck.log')
        failed.append(dict(task=d.parent.name,status=read(d)['status'],collisions=len(read(d)['collisions'])))
samples.sort()
for x,y in zip(samples,samples[1:]):
    need(datetime.fromisoformat(x[1])<=datetime.fromisoformat(y[0]),'overlap')
signed=len(receipts['slotcms'])==2
for cpu in arches:
    def row(key):return receipts['slot'+key][cpu]
    spec=inv[cpu]
    notes=row('blank')['notes']
    need(row('blank')['installer_cms']==cpin and row('blank')['rescue']==assets[media(cpu)] and row('check')['artifact_readback'],'installer')
    need(len(row('reject')['refused'])==5 and row('reject')['approved_manifest']==spec['update']['manifest_sha256'],'trust')
    need(row('cut')['notes']==notes==row('offline')['notes'] and row('offline')['recovery_unlock'],'files')
    need(row('first')['initial_A']==row('cut')['recovered_A']==row('back')['original']['A'],'A digest')
    need(row('first')['confirmed_B']==row('back')['original']['B'] and row('first')['confirmed_B']['prefix_sha256']==spec['root_sha256'],'B digest')
    need(row('retry')['roots']==row('back')['recovered']==row('back')['original'],'unchanged slots')
    need(all(row(stage)['manifest']==spec['update']['manifest_sha256'] for stage in ('first','back','retry','cut')),'matching signed manifests')
    if signed:need(row('cms')['accepted'] and row('cms')['altered_refused'] and row('cms')['cms']==sha(other/'release-index.cms'),'index signature')
    collect(other/'public-signatures'/(cpu+'-update.cms'))
if signed:collect(other/'release-index.cms')
kit_dir=other/'Index-Offline-Signing'
need(sha(kit_dir/'SHA256SUMS')==receipts['slotindex']['both']['kit_manifest'],'offline kit')
subprocess.run(['shasum','-a','256','--quiet','-c','SHA256SUMS'],cwd=kit_dir,check=True)
for path in kit_dir.iterdir():collect(path)
src=out/'source'
src.mkdir()
for path in sorted([*scripts.glob('core06*.*'), *scripts.glob('f18_slot*.py'), scripts/'f18_queue.py',
          scripts/'roadmap_progress.py', scripts/'test-fresh-retention-ab.py',scripts/'check-1312-r2-file-salvage.py',
          scripts.parent/'rescue/src/main.rs']):
    dest=src/path.name
    shutil.copyfile(path,dest)
    collect(dest)
write(out/'evidence.sha256',''.join(f'{v}  {k}\n' for k,v in sorted(ledger.items())))
subprocess.run(['shasum','-a','256','--quiet','-c',out/'evidence.sha256'],cwd=other,check=True)
write(out/'verified.json',dict(index=p['index'],signed_index=signed,stages=receipts,serial=samples,attempts_excluded=failed,files=len(ledger),physical_arm64='pending',binding=probe,engineering=comparisons))
lines=['# ZunoOS 1.3.19 · CORE-06','',f'**{10+int(signed)}/11 additional stages with successful runs.** Private QEMU evidence only. Physical ARM64 pending. No Beta approval or publication.',
    '', 'Frozen index SHA-256  ',p['index'],'',
    ('Detached CMS accepted and changed index refused by both guests. CMS SHA-256  \n'+sha(other/'release-index.cms')) if signed else 'Owner CMS pending. Installer and update signatures were checked separately. The offline kit tests alone do not authenticate this index.',
    '','| Scope | x86-64 | ARM64 |','|---|---|---|']
for stage,label,shared in stages:
    lines.append('| '+label+' | '+' | '.join(('Pass on retry' if stage=='slotblank' else 'Pass') if ('both' if shared else cpu) in receipts[stage] else 'Pending' for cpu in arches)+' |')
lines+=['','## Recovery binding incident','',
    'ARM64 attempt 1 provisioned but cryptsetup refused during binding. No export took place. The first attempt remains failed. See slotblank-arm64-1/arm64/install.log.',
    f"On a disposable child, {probe['successful_binds']}/10 binds succeeded with {probe['unique']} distinct digests. Of 20 raw loop probes, {probe['absent_nodes']} initially lacked the partition node and {probe['uuid_failures']} failed the UUID check. The original helper did not identify which cryptsetup call failed. No claim of a fixed signed image.",
    '','The engineering binary maps only the validated state offset and size for read-only UUID lookup. It was loaded from a separate test disk into each rescue guest. The signed installer still uses partition discovery.',
    *[f"- {cpu} · stock {v['stock_passes']}/30, engineering {v['comparison_passes']}/30. All successful binding hashes agreed. An invalid header and an existing output were refused." for cpu,v in comparisons.items()],
    '','## Test boundaries','',
    'The initial Files script expected a page event that the Escape path does not emit. New overlays used copies compared against the successful exports. The revised workflow checks Home focus and shutdown. Refusal testing explicitly creates the valid local staging file with 0600 and checks refusal with 0400 first.',
    'The first offline export returned success but logged a failed DISCARD on vdc. That run was excluded. The test formatter now uses nodiscard on the newly created empty transfer file. The clean reruns still use the full readback, filesystem checks and I/O error filter.',
    'The first ARM64 picker job stopped at its prerequisite check before booting. It was repeated after the missing clean install receipt became available.',
    'The recovery-tool comparison used the original workspace disks as backing files and separate disposable overlays. The alternate tool was never substituted into the signed installer. No physical ARM64, USB, publication or deployment work was performed.',
    'Probe 1 lacked seq and executed no loop. Probe 2 included a shell prompt on the first line. Both were excluded and repeated with explicit iteration counts. The earlier raw log remains available.',

    'Both blank disks started with 1.3.10 on A from the unchanged signed 1.3.16 revision 2 installer. Separate children exercised refusal, interruption and the first desktop update to 1.3.19 on B.',
    'Refusal tests used temporary serial instrumentation and a restored boot configuration. Checks cover a foreign signer, other architecture, damaged payload, early clock and stale CRL. No production key was revoked.',
    'The interruption paused the installer and stopped QEMU after a partial write. This checks interrupted installation. It does not simulate an electrical power loss or torn sector.',
    'A B-only session mask triggered automatic fallback. Retry removed only that fixture and preserved the recovered boot environment. Two further B boots reopened both notes.',
    'Signed rescue unlocked the recovered 1.3.19 disk read-only with the recovery credential. Both notes were copied into a separate 1.3.10 child, checked for hashes, owner and permissions, then reopened in Files.',
    '',f'{len(samples)} queue records used, including the completed install portions of two UI attempts, {sum(x[3] for x in samples)} samples, no detected overlaps in the accepted set. {len(ledger)} retained evidence files verified. The queue samples processes periodically and cannot exclude activity between samples.']
for cpu in arches:
    r=receipts['slotretry'][cpu]
    lines+=['','## '+cpu,'','~~~','Installer '+assets[media(cpu)],'Update '+assets[update(cpu)],'Manifest '+r['manifest'],
            'A full '+r['roots']['A']['partition_sha256'],'B full '+r['roots']['B']['partition_sha256'],'B payload '+inv[cpu]['root_sha256'],
            *[k+' '+v for k,v in receipts['slotoffline'][cpu]['notes'].items()],'~~~']
lines+=['','## Excluded attempts and partial runs','']+[f"- {v['task']} · exit {v['status']} · {v['collisions']} collision samples" for v in failed]
write(out/'Verified-results.md','\n'.join(lines)+'\n')
write(out/'SHA256SUMS',''.join(sha(out/k)+'  '+k+'\n' for k in ['evidence.sha256','verified.json','Verified-results.md']))
subprocess.run(['shasum','-a','256','-c','SHA256SUMS'],cwd=out,check=True)
print('Reviewed',len(ledger),'files, signed release index',signed)
