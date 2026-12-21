"""Freeze tested R5 rescue disks and byte-identical R4 signed update bundles."""
from core06_r5 import *
import copy
need(arch=='both' and not os.path.lexists(r5) and shutil.disk_usage(sea).free>15*2**30,'new R5 package')
need(pair()==auth(),'enrolled template signatures')
inv=copy.deepcopy(records)
proof={}
checks={}
jobs=[]
work.mkdir()
for name in ('inventory','evidence','docs'):(work/name).mkdir()
order=('arm64','amd64')
for step in ('make','install'):
    for cpu in order:jobs.append(job5(step,cpu)[0].name)
for cpu in order:
    build,b=job5('make',cpu)
    test,t=job5('install',cpu)
    rescue=inv[cpu]['rescue']
    source=Path(b['file'])
    need(source==scratch/build.name/media(cpu) and b['binary']==sha(binary(cpu))==t['binary'] and
        b['template']==rescue['template_sha256'] and b['original']['sha256']==inputs4[media(cpu)]==rescue['sealed_installer_sha256']
        and b['assembly']==sha(build/'assembly.log') and b['recipe']==sha(scripts/'core06-r5-assemble.sh'),'assembly identity')
    need(t['build']==build.name and t['fresh'] and t['desktop']=='1.3.10 A' and t['image']==b['media']['sha256']
        and t['uuid_verified'] and t['pin']==rescue['signed_pin_sha256'] and t['notes']==salvage['hashes']
        and t['initial_A']['partition_sha256']==rescue['slot_a_partition_sha256'] and t['fsck_passes']==[5,5],'install identity')
    for stage,h in t['logs'].items():
        path=test/cpu/(stage+'.log' if stage in ('prepare','install') else stage+'/boot.log')
        need(sha(path)==h,'trial log')
    trace(test/cpu/'install.log',['R5_INSTALLER_CHECKED','RESCUE_PIN_VERIFIED','M12_BOOT_UUID_STAGED',
        'M12_BOOT_UUID_VERIFIED','M12_INSTALL_COMPLETE','BINDING_CREATED sha256='+t['binding'],t['binding']+'  installed.binding','FULL_EXPORT_MATCH'])
    need(stable(source)==b['stamp'],'immutable rescue')
    (work/'media'/cpu).mkdir(parents=True)
    with (work/media(cpu)).open('xb') as w:need(measure(source,w)==b['media'],'rescue readback')
    checks[media(cpu)]=t['image']
    key=update(cpu)
    with (r4/key).open('rb') as src,(work/key).open('xb') as dst:
        shutil.copyfileobj(src,dst,1024**2)
        dst.flush()
        os.fsync(dst.fileno())
    checks[key]=sha(work/key)
    need(checks[key]==inputs4[key]==inv[cpu]['update']['bundle_sha256'],'unchanged update')
    rescue.update(previous_installer_sha256=inputs4[media(cpu)],sealed_installer_sha256=t['image'],
        installer_binary_sha256=t['binary'],installer_binary_bytes=b['bytes'],installer_previous_binary_sha256=b['previous_binary'])
    proof[cpu]=dict(assembly_sha256=b['assembly'],logs=t['logs'],installed_version='1.3.10',verified_uuid=True,
        verified_binding=True,verified_export_bytes=t['export_bytes'],cold_note_previews=2)
    print('Staged verified media',cpu,t['image'])
need(job5('install','arm64')[1]['binding']!=job5('install','amd64')[1]['binding'],'distinct recovery records')
write(work/'docs/Rescue-operator.txt','''ZunoOS 1.3.19 R5 · Private QEMU rehearsal
Verify the detached release-index CMS against the enrolled bootstrap identity
and verify all indexed files before using this package for a signed rehearsal.
Use only matching media under media/amd64 or media/arm64. Attach
managed-alpha-rescue.img read-only with the corresponding QEMU rescue profile.
Use an isolated blank 16 GiB virtual workspace formatted ext4 and labelled
ZUNOWORK for export. Never attach a physical disk or a live user disk.
Boot the exported installation on slot A. Select managed-alpha-update.raucb
in the desktop update picker. Reboot and confirm 1.3.19 on B before testing rollback.
Preserve the recovery material separately. Stop on any failed storage or trust check.
''')
write(work/'docs/Version-and-scope.txt','''ZunoOS 1.3.19 Managed Alpha · QEMU revision 5
Private test candidate only. No hardware installation or distribution.
R5 stages the boot filesystem UUID on a private temporary file before loop attachment.
Allow 64 MiB of additional temporary space. The template, its rescue signature and
the signed 1.3.19 B update are unchanged from R4. The existing guard covers this
1.3.10 A and 1.3.19 B pair. The R5 index must be signed and verified before use.
ARM64 firmware and GRUB console diagnostics remain open. Physical ARM64 is pending.
''')
write(work/'evidence/Rescue-validation.json',dict(architectures=proof,uuid_review_sha256=review_id))
write(work/'inventory/source-inventory.json',dict(parent,prior_index_sha256=ipin,prior_cms_sha256=cpin,
    architectures=inv,rebuild='R5 replaces the rescue installer only. Signed template pins and updates retained from R4.'))

rows=[]
for f in sorted(work.rglob('*')):
    if not f.is_file():continue
    f.chmod(0o400)
    key=f.relative_to(work).as_posix()
    if key not in checks:checks[key]=sha(f)
    cpu,kind=verify['MEDIA'].get(key,('all','support'))
    rows.append(dict(path=key,arch=cpu,kind=kind,bytes=f.stat().st_size,sha256=checks[key]))
need(len(rows)==8 and set(verify['MEDIA'])<=checks.keys(),'inventory')
idx=work/'release-index.json'
write(idx,dict(schema=1,candidate=cid5,channel='managed-alpha',version='1.3.19',track='qemu-alpha',enrollment_sha256=enrollment,
        source_inventory_sha256=checks['inventory/source-inventory.json'],artifacts=rows))
checks[idx.name]=sha(idx)
write(work/'SHA256SUMS',''.join(f'{checks[k]}  {k}\n' for k in sorted(checks)))
for f in (idx,work/'SHA256SUMS'):f.chmod(0o400)
need(not os.path.lexists(r5),'destination')
work.rename(r5)
finish5(index=sha(r5/idx.name),checksums=sha(r5/'SHA256SUMS'),jobs=jobs,
                stamps={k:stable(r5/k) for k in [*checks,'SHA256SUMS']})
print('Frozen. Pending independent readback',checks[idx.name])
