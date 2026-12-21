"""Consolidate uncontested 1.3.16 R2 trials. Keep the per-attempt logs intact."""
from f18_trial import *
from datetime import datetime
inv,assets=inputs()
rows={}
order=[]
files=[]
links=[]
for cpu in arches:
    clean,picker,revert=[completed(k,cpu) for k in ('clean','picker','revert')]
    i,b,a=[read(d/'verified.json') for d in (clean,picker,revert)]
    need(i['index']==b['index']==a['index']==ipin and i['cms']==cpin,'R2')
    need(i['rescue']==assets[media(cpu)] and b['bundle']==assets[update(cpu)],'media')
    need(clean.name==b['clean'] and picker.name==a['picker'],'lineage')
    need(a['restored_A']==b['initial_A'] and a['retained_B']==b['confirmed_B'] and
         b['confirmed_B']['prefix_sha256']==inv[cpu]['root_sha256'],'root checks')
    for d,doc,disk in ((clean,i,'installed'),(picker,b,'first-update-B'),(revert,a,'restored')):
        need(doc['disk']==stamp(root/d.name/cpu/(disk+'.qcow2')),'checkpoint changed')
        order.append(read(d/'serial.json'))
        files.extend(p for p in d.rglob('*') if p.is_file())
    rows[cpu]=dict(install=i,update=b,rollback=a)
    name='x86-64' if cpu=='amd64' else 'ARM64'
    def link(label,d,f):return f'[{label}](../{d.name}/{cpu}/{f})'
    links.append(' · '.join([name,link('Install',clean,'install.log'),link('Picker',picker,'first-update/review.png'),
                 link('Update verified',picker,'first-update/ready.png'),link('Confirmed B',picker,'first-update-B/system.png'),
                 link('Operator selection',revert,'operator/control.log'),link('Restored A',revert,'restored/system.png'),
                 link('Cancelled review',revert,'restored/cancel.png')]))
order.sort(key=lambda s:s['start'])
need(all(datetime.fromisoformat(a['end'])<=datetime.fromisoformat(b['start']) for a,b in zip(order,order[1:])),'isolation')
all_attempts=sorted([read(p) for k in ('clean','picker','revert') for p in evidence.glob(k+'-*-*/serial.json')],key=lambda s:s['start'])
other=[s for s in all_attempts if s not in order]
need(not other or (evidence/'clean-attempts.md').is_file(),'document other attempts')
secrets=[v.encode() for keyset in read(scripts.parent/'config/c2-credentials.local.json').values() for v in keyset.values()]
for p in files:
    if p.suffix in ('.txt','.json','.log'):
        raw=p.read_bytes()
        need(not any(v in raw for v in secrets),'credential found in '+str(p))
        need(not re.search(rb'File system check failed|fsck exited|ZUNO_RESCUE_FS REFUSED|Kernel panic|Oops:|EXT4-fs error|SQUASHFS error|I/O error|HEALTH_FAILED|oom-kill|worker query timed out',raw),'review '+str(p))
dest=evidence/'clean-install'
dest.mkdir()
write(dest/'verification.json',dict(candidate=candidate,index=ipin,cms=cpin,enrollment=enrollment,architectures=rows))
write(dest/'execution.json',dict(accepted=order,other=other))
src=dest/'source'
src.mkdir()
for name in ['f18_'+s for s in ('queue','common','trial','vm','clean','desktop','picker','revert','finish')]+['storage-profile-rescue','rehearse-1311-clean-install','first-picker-installer-1312','fresh-apps-ui','test-fresh-retention-ab','audit-desktop-update-trial']:
    (src/(name+'.py')).write_bytes((scripts/(name+'.py')).read_bytes())
report=f"""# ZunoOS 1.3.16 Managed Alpha · QEMU revision 2

**Clean install, first desktop update and operator rollback passed on both QEMU architectures.**

| Guest | Fresh A | Desktop picker and cold boot | Operator rollback and cold boot |
|---|---|---|---|
| x86-64 BIOS | 1.3.10 | 1.3.16 B confirmed | 1.3.10 A healthy |
| ARM64 UEFI | 1.3.10 | 1.3.16 B confirmed | 1.3.10 A healthy |

The R2 rescue media provisions 1.3.10. Revision 2 identifies the package. The updated system displays 1.3.16.

## What was checked

1. Verified the detached release-index CMS against the pinned enrollment and checked the rescue and update digests against the signed inventory. [Signature and mutation tests](../signed/Signed-index-results.md) were performed separately.
2. Prepared new 16 GiB workspace disks on Seagate. Provisioned encrypted installations with the signed template and verified the recovery binding. Compared all 9,332,326,400 bytes of each installation against its new exported virtual disk.
3. Checked all five C2ROOT passes and the explicit read-only verification before each rescue prompt, including the operator fixture. The earlier “File system check failed but did not detect errors” warning was absent from the accepted runs.
4. Logged in graphically on A, selected the one listed bundle, reviewed and submitted it once. Checked the signed manifest and verity result, worker completion and visible confirmation. Shut down, cold-booted B, checked confirmation, health and graphical login, and read the version and slot in System.
5. On a child of each confirmed B disk, used the existing temporary serial test fixture. It restored and checksum-checked GRUB before running the operator command `rauc status mark-active other`. Verified A-first boot order and shut down. A normal cold boot selected A. Graphical login and System confirmed 1.3.10. Reopened the picker and cancelled the genuine update review. No update worker started.
6. Compared both complete root partitions offline. A matched the original installation and B matched its confirmed state after rollback. The B payload matched the signed digest on both reads.

## Evidence

{links[0]}

{links[1]}

[Hashes and disk identities](verification.json) · [Queue records](execution.json) · [Checksums](SHA256SUMS)

The six accepted jobs ran serially between {order[0]['start']} and {order[-1]['end']}. An exclusive lock covered QEMU and disk scans. Across {sum(r['samples'] for r in order)} approximately one-second samples, the monitor detected no conflicting jobs in these runs. Sampling cannot exclude activity between observations.

{('[Other attempts](../clean-attempts.md)' if other else 'No failed or overlapping attempts were excluded.')}

This checks operator rollback from healthy B. Automatic fallback from a failed boot is a separate scenario. Physical ARM64 and independent tester feedback remain pending. No deployment or publication.
"""
write(dest/'Verified-results.md',report)
files.extend(p for p in dest.rglob('*') if p.is_file())
sums=''.join(sha(p)+'  '+os.path.relpath(p,dest)+'\n' for p in sorted(files))
write(dest/'SHA256SUMS',sums)
for line in (dest/'SHA256SUMS').read_text().splitlines():
    h,name=line.split('  ',1)
    need(sha(dest/name)==h,name)
print('Verified',len(files),'evidence files',dest)
