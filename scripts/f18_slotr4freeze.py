"""Assemble only from R4 sealed media tied to the three acceptance reports."""
from core06_r4_package import *
import copy
need(arch=='both' and not os.path.lexists(r4) and shutil.disk_usage(sea).free>12*2**30,'new private package')
anchors={'review':'0199ce836e77345a8b63f2242546720085d56e52af9d8c18e3c1cda22b47c5a1',
         'auto':'70e78f71ccd07b700d398b2d6bb261a211baf4b100e983216ad0c7fb28100e7c',
         'retryaudit':'d5646d1d6ec683793c6253baa809f1bf6b250099f66c1a07778594601885db4b'}
audits={}
for stage,h in anchors.items():
    job,v=signed_job(stage,'both')
    audit=read(job/'audit.json')
    need(sha(job/'audit.json')==v['audit']==h and sha(job/'Verified-results.md')==v['report'] and
         sha(job/'evidence.sha256')==audit['evidence'] and audit['request']==request_id,stage)
    for row in (job/'evidence.sha256').read_text().splitlines():
        expected,rel=row.split('  ',1)
        path=(job/rel).resolve()
        need(path.is_relative_to(other) and path.is_file() and path.stat().st_size<64*1024**2 and sha(path)==expected,
             'reviewed evidence '+rel)
    audits[stage]=audit
pub=pair()
need(pub==auth(),'enrolled signatures')
need(audits['retryaudit']['rollback']==anchors['auto'] and
     (audits['review']['parent_index'],audits['review']['parent_cms'])==(ipin,cpin),'R4 prior checks')
parent=read(inv)
inv=copy.deepcopy(refs)
proof={}
checks={}
work.mkdir()
for name in ('inventory','evidence','docs'):(work/name).mkdir()
for cpu in arches:
    seal,s=signed_job('seal',cpu)
    src=scratch/seal.name
    a=audits['review']['architectures'][cpu]
    back,retry=[audits[i]['results'][cpu] for i in ('auto','retryaudit')]
    job,m=r4_job('make',cpu)
    need(s['build']==job.name and m['template']==pub[cpu]['template'] and m['pin']==pub[cpu]['pin']
         and m['assembly']==sha(job/'assembly.log') and m['policy']==sha(policy)
         and m['reference']['A']==s['partition'] and m['reference']['B']==inv[cpu]['root_sha256']
         and m['reference']['size']==inv[cpu]['root_bytes'],'guard binding')
    sig=pub[cpu]
    need(a['template']==s['signer']==sig and a['rescue']==s['sealed'] and s['file']==str(src/media(cpu))
         and s['partition']==a['A']['partition_sha256'] and set(a['integrity'])=={'wrong','missing','short','damaged'}
         and a['notes']==back['notes']==retry['notes'] and a['binding']==back['binding']==retry['binding']
         and sig['signature']==back['signature']==retry['signature']
         and back['roots']==retry['roots']==dict(A=a['A'],B=a['B']) and len(a['notes'])==2
         and retry['bundle']==a['update']==s['bundle']==baseline['assets'][update(cpu)]==inv[cpu]['update']['bundle_sha256'],'reviewed pair')
    r=inv[cpu]['rescue']
    r.update(previous_installer_sha256=r['sealed_installer_sha256'],sealed_installer_sha256=s['sealed']['sha256'],
         cms_sha256=sig['signature'],signed_pin_sha256=sig['pin'],template_sha256=sig['template'],
         rescue_leaf_der_sha256=sig['leaf'],slot_a_partition_sha256=s['partition'],updater_sha256=s['worker'])
    r['boot_integrity']=dict(kernel_sha256=m['kernel'],kernel_encoding='gzip' if cpu=='arm64' else 'original',
        initrd_sha256=m['initrd'],grub_config_sha256=m['cfg'],verifier_sha256=m['guard'],
        root_a_bytes=2**30,root_b_bytes=m['reference']['size'],boot_used_kib=m['used'],boot_total_kib=m['capacity'])
    proof[cpu]=dict(template_verified=True,swapped_and_altered_pins_refused=True,initial_install=True,
         desktop_update=True,manual_rollback=True,automatic_rollback=True,retry_confirmed=True,
         root_faults_refused=sorted(a['integrity']),verified_boot_logs=sum(map(len,a['verified_logs'])))
    (work/'media'/cpu).mkdir(parents=True)
    for key,old in [(media(cpu),s['stamp']),(update(cpu),s['update_stamp'])]:
        source=src/key
        dest=work/key
        need(stable(source)==old,'sealed source')
        with dest.open('xb') as w:
            if key==media(cpu):
                need(measure(source,w)==s['sealed'],'raw copy')
                h=s['sealed']['sha256']
            else:
                with source.open('rb') as f:shutil.copyfileobj(f,w,1024**2)
                w.flush()
                os.fsync(w.fileno())
                h=sha(dest)
                need(h==s['bundle'],'bundle')
        need(stable(source)==old and dest.stat().st_size==source.stat().st_size,'unchanged')
        checks[key]=h
        print('Staged',key,h)
write(work/'docs/Rescue-operator.txt','''ZunoOS 1.3.19 R4 · Private QEMU rehearsal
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
write(work/'docs/Version-and-scope.txt','''ZunoOS Managed Alpha 1.3.19 · QEMU revision 4
Private test package only. No publication, deployment or hardware installation.
R4 verifies the selected SquashFS root before mounting. The ARM64 kernel is compressed.
The fixed checks cover only this 1.3.10 A and 1.3.19 B pair. They require trusted boot files.
Do not substitute other root images. A future release needs matching boot metadata.
ARM64 firmware and GRUB serial diagnostics remain open.
Both rebuilt rescue templates have new signatures. Signed 1.3.19 updates are unchanged.
The index needs its own detached bootstrap signature. Prior image tests are
summarized in Rescue-validation.json. Physical ARM64 qualification remains pending.
''')
write(work/'evidence/Rescue-validation.json',dict(architectures=proof,audit_sha256=anchors))
write(work/'inventory/source-inventory.json',dict(prior_index_sha256=ipin,prior_cms_sha256=cpin,
    installer_version='1.3.10',update_version='1.3.19',architectures=inv,
    update_signing_request_sha256=parent['update_signing_request_sha256'],rescue_signing_request_sha256=request_id,
    recovery_source_sha256=parent['recovery_source_sha256'],rebuild='Verify SquashFS before mount and compress the ARM64 boot kernel. New signed rescue templates and unchanged signed update bundles.'))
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
write(idx,dict(schema=1,candidate=cid,channel='managed-alpha',version='1.3.19',track='qemu-alpha',enrollment_sha256=enrollment,
        source_inventory_sha256=checks['inventory/source-inventory.json'],artifacts=rows))
checks[idx.name]=sha(idx)
write(work/'SHA256SUMS',''.join(f'{checks[k]}  {k}\n' for k in sorted(checks)))
for f in (idx,work/'SHA256SUMS'):f.chmod(0o400)
need(not os.path.lexists(r4),'destination')
work.rename(r4)
package_receipt(arch=arch,index=sha(r4/idx.name),checksums=sha(r4/'SHA256SUMS'),audits=anchors,
                stamps={k:stable(r4/k) for k in [*checks,'SHA256SUMS']})
print('Frozen. Pending independent readback',checks[idx.name])
