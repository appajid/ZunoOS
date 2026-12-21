"""Verify paired recovery and retry records, then write a private HD2 report."""
from f18_trial import *
from datetime import datetime
from f18_vm import strict_fsck
inv,assets=inputs()
records={}
files=[]
queue=[]
links=[]
errors=re.compile(r'File system check failed|fsck exited|ZUNO_RESCUE_FS REFUSED|Kernel panic|Oops:|EXT4-fs error|SQUASHFS error|I/O error|oom-kill|worker query timed out')
secrets=[v.encode() for d in read(scripts.parent/'config/c2-credentials.local.json').values() for v in d.values()]
for cpu in arches:
    fa,rt=completed('fallback',cpu),completed('retry',cpu)
    f,r=[read(d/'verified.json') for d in (fa,rt)]
    record=inv[cpu]
    need(f['arch']==r['arch']==cpu and r['fallback']==fa.name and f['index']==r['index']==ipin and f['cms']==r['cms']==cpin,'candidate')
    need(f['manifest']==r['manifest']==record['update']['manifest_sha256'] and r['bundle']==assets[update(cpu)] and r['rescue']==assets[media(cpu)],'signed components')
    need(f['original']==f['recovered']==r['roots'] and r['roots']['B']['prefix_sha256']==record['root_sha256'],'hash comparisons')
    need(r['chain'][3:]==f['chain'] and all(stamp(Path(x['chain'][0]))==x['disk'] for x in (r,f)),'recovered lineage')
    for d in (fa,rt):
        queue.append(read(d/'serial.json'))
        files.extend(p for p in d.rglob('*') if p.is_file())
    for log in (fa/cpu/'fixture.log',rt/cpu/'clear-fault.log'):
        text=log.read_text(errors='replace')
        strict_fsck(text,'C2ROOT')
        need('ZUNO_RESCUE_FS VERIFIED device=/dev/vda3 passes=5' in text,'rescue')
    env=(rt/cpu/'clear-fault.log').read_text(errors='replace')
    state=dict(re.findall(r'\b(ORDER|[AB]_(?:TRY|OK))=([AB] [AB]|[0-9]+)',env))
    need(state.get('B_TRY')=='1' and state.get('A_TRY')=='0' and state.get('ORDER')=='B A','expected recovered state')
    events={}
    for name,d,slots in [('fallback',fa,'BA'),('cold-boot',fa,'A'),('retry',rt,'A'),('retry-B',rt,'B')]:
        folder=d/cpu/name
        t=(folder/'boot.log').read_text(errors='replace')
        need(''.join(re.findall('GRUB_SELECT slot=([AB])',t))==slots and t.count('HEALTH_FAILED')==t.count('reboot: Restarting system')==int(name=='fallback'),'boot sequence')
        need(t.count('CONFIRM_MARKED slot=')==1 and 'CONFIRM_MARKED slot='+slots[-1] in t,'confirmation')
        want='1.3.16' if slots[-1]=='B' else '1.3.10'
        need(want+' | slot '+slots[-1] in (folder/'system.txt').read_text() and
            'HEALTHY slot='+slots[-1]+' version='+want in t and 'LOGIN_ACTIVE' in t and 'reboot: Power down' in t,'visible identity')
        if d==fa:
            need('TRUST_REFUSED inactive_slot_untouched=1' in t and 'update refused or failed' in (folder/'result.txt').read_text().lower(),'negative control')
        if name=='retry':
            need('update verified' in (folder/'ready.txt').read_text().lower() and 'ZUNO_TRUST VERIFIED manifest_sha256='+r['manifest']+' payload_verity=1' in t,'signed retry')
        events[name]=re.findall(r'(?:ZUNO_M9 (?:GRUB_SELECT|CONFIRM_MARKED|HEALTH_FAILED|HEALTHY|INSTALL_WORKER_BEGIN|INSTALL_WORKER_COMPLETE|TRUST_REFUSED)|ZUNO_TRUST VERIFIED|ZUNO_UPDATE_UI (?:FILES|READY|SUBMITTED|REFUSED)|reboot: (?:Restarting system|Power down))[^\r\n]*',t)
    records[cpu]=dict(failure_and_recovery=f,retry=r,recovered_boot_environment=state,events=events)
    def link(label,d,file):
        p=d/cpu/file
        need(p.is_file(),str(p))
        return '['+label+'](../'+str(p.relative_to(evidence))+')'
    links.append(' · '.join(['x86-64' if cpu=='amd64' else 'ARM64',link('Boot log',fa,'fallback/boot.log'),
        link('Recovered A',fa,'fallback/system.png'),link('Cold A',fa,'cold-boot/system.png'),
        link('Retry confirmation',rt,'retry/ready.png'),link('Confirmed B',rt,'retry-B/system.png')]))
queue.sort(key=lambda x:x['start'])
need(all(datetime.fromisoformat(x['end'])<=datetime.fromisoformat(y['start']) for x,y in zip(queue,queue[1:])),'serialized')
attempts=[read(p) for k in ('fallback','retry') for p in evidence.glob(k+'-*-*/serial.json')]
others=[s for s in attempts if s not in queue]
need(not others or (evidence/'recovery-attempts.md').is_file(),'review other attempts')
for p in files:
    if p.suffix in ('.log','.txt','.json'):
        data=p.read_bytes()
        need(not any(v in data for v in secrets),'credential in '+str(p))
        need(not errors.search(data.decode(errors='replace')),'unexpected diagnostic '+str(p))
dest=evidence/'automatic-rollback-retry'
dest.mkdir()
write(dest/'verification.json',dict(candidate=candidate,index_sha256=ipin,cms_sha256=cpin,enrollment_sha256=enrollment,architectures=records))
write(dest/'execution.json',dict(accepted=queue,other_attempts=others))
src=dest/'source'
src.mkdir()
for name in ['f18_'+s for s in ('queue','common','trial','desktop','vm','recovery_common','fallback','retry','recovery')]+['test-picker-1312-auto-rollback','test-signed-picker-1312','retry-clean-package-1312-r2','first-picker-installer-1312','fresh-apps-ui','audit-desktop-update-trial']:
    (src/(name+'.py')).write_bytes((scripts/(name+'.py')).read_bytes())
report=f"""# ZunoOS Managed Alpha 1.3.16 revision 2
## Automatic rollback and desktop update retry

**Both QEMU guests recovered to A automatically after the injected B failure. Both then installed and confirmed B from the desktop picker.**

| Guest | Initial trial | Automatic recovery | Next cold boot | Signed retry |
|---|---|---|---|---|
| x86-64 BIOS | B 1.3.16 failed health check | A 1.3.10 confirmed | A 1.3.10 | B 1.3.16 confirmed |
| ARM64 UEFI | B 1.3.16 failed health check | A 1.3.10 confirmed | A 1.3.10 | B 1.3.16 confirmed |

### Procedure and evidence

1. Started from each [clean install](../clean-install/Verified-results.md) after the picker staged B and before its first boot. Verified the detached release-index CMS, inventory, rescue and bundle hashes. Checked the staged root partitions against the original A and the previously confirmed B.
2. On a disposable Seagate overlay, masked zuno-session.service only on B. The fixture preserved boot order and trial counters. B failed the health deadline and triggered one automatic reboot. Neither guest confirmed B or required manual slot selection.
3. A passed health checks and graphical login, then did so again after a cold boot. On both A boots the desktop picker reviewed the valid update, cancelled it and refused a malformed bundle. Neither root partition changed.
4. On a child of the recovered disk, compared the test mask against the expected change and restored the original GRUB configuration. The recovered boot environment including counters compared byte for byte. Both disks still listed B first with B_TRY=1 and A_TRY=0. The failed B attempt was recorded, and the boot logs show A selected without any manual change to the slot order.
5. Retried the packaged update once through the desktop picker. Checked manifest authentication, payload verity, visible update confirmation, orderly shutdown and a direct cold boot of B. Confirmed health, graphical login and System display. Both complete 1 GiB root partitions matched the staged baseline after retry. The B payload matched the signed digest.
6. All twelve new overlays passed qemu-img checks. All four rescue boots completed five read-only filesystem passes before the prompt. The earlier “File system check failed but did not detect errors” warning was absent.

{links[0]}

{links[1]}

[Hashes, boot events and disk lineage](verification.json) · [Queue records](execution.json) · [Evidence checksums](SHA256SUMS)

The queue held an exclusive lock across QEMU, disk checks and hashing. The four accepted jobs ran from {queue[0]['start']} to {queue[-1]['end']}. Across {sum(s['samples'] for s in queue)} roughly one-second samples, the monitor detected no conflicting jobs. Activity between samples cannot be ruled out.

{('[Other attempts](../recovery-attempts.md)' if others else 'No failed or overlapping test attempts were excluded.')}

Scope is one failed initial desktop-session trial and one signed retry per architecture. Physical ARM64 and independent Alpha feedback remain pending. No publication or deployment.
"""
write(dest/'Verified-results.md',report)
files.extend(p for p in dest.rglob('*') if p.is_file())
write(dest/'SHA256SUMS',''.join(sha(p)+'  '+os.path.relpath(p,dest)+'\n' for p in sorted(files)))
for line in (dest/'SHA256SUMS').read_text().splitlines():
    h,name=line.split('  ',1)
    need(sha(dest/name)==h,name)
print('Verified',len(files),'files',dest)
