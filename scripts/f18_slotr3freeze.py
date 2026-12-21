"""Assemble only from R3 sealed media tied to the three acceptance reports."""
from core06_r3_package import *
import copy
need(arch=='both' and not os.path.lexists(r3) and shutil.disk_usage(sea).free>12*2**30,'new private package')
anchors={'review':'aa4a35e3ba8e8bbfdc8668b230cf6e3093809520daa44c4fdd2d9c30c2df4462',
         'auto':'a2dd0c4c65f4889f1886a21f3bf21a30a150dd53cb9e7ee4c12595b597d5cd9e',
         'retryaudit':'042d5c36d2cd00790ae042ffe46c2836c6d24fb33045b2ce3b9e64b4b4466013'}
audits={}
for stage,h in anchors.items():
    job,v=prior_job(stage,'both')
    audit=read(job/'audit.json')
    need(sha(job/'audit.json')==v['audit']==h and sha(job/'Verified-results.md')==v['report'] and
         sha(job/'evidence.sha256')==audit['evidence'] and audit['request']==request_id,stage)
    audits[stage]=audit
pub=pair()
need(pub==auth(),'enrolled signatures')
parent=read(inventory)
inv=copy.deepcopy(refs)
proof={}
checks={}
work.mkdir()
for name in ('inventory','evidence','docs'):(work/name).mkdir()
for cpu in arches:
    seal,s=prior_job('seal',cpu)
    src=scratch/seal.name
    a=audits['review']['architectures'][cpu]
    back,retry=[audits[i]['results'][cpu] for i in ('auto','retryaudit')]
    m=a['measured']
    sig=pub[cpu]
    need(a['template']==s['signer']==sig and a['rescue']==s['sealed'] and s['file']==str(src/media(cpu))
         and s['partition']==a['A']['partition_sha256'] and m['seal']==seal.name and not m['kills'] and not m['max_events']
         and back['roots']==retry['roots']==dict(A=a['A'],B=a['B']) and len(a['notes'])==2
         and retry['bundle']==a['update']==s['bundle']==assets[update(cpu)]==inv[cpu]['update']['bundle_sha256'],'reviewed pair')
    r=inv[cpu]['rescue']
    r.update(previous_installer_sha256=r['sealed_installer_sha256'],sealed_installer_sha256=s['sealed']['sha256'],
         cms_sha256=sig['signature'],signed_pin_sha256=sig['pin'],template_sha256=sig['template'],
         rescue_leaf_der_sha256=sig['leaf'],slot_a_partition_sha256=s['partition'],updater_sha256=s['worker'])
    proof[cpu]=dict(template_verified=True,swapped_and_altered_pins_refused=True,initial_install=True,
         desktop_update=True,manual_rollback=True,automatic_rollback=True,retry_confirmed=True,
         updater_peak_bytes=m['peak'],updater_max_events=m['max_events'],updater_kills=m['kills'])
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
write(work/'docs/Rescue-operator.txt','''ZunoOS 1.3.19 R3 · Private QEMU rehearsal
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
write(work/'docs/Version-and-scope.txt','''ZunoOS Managed Alpha 1.3.19 · QEMU revision 3
Private test package only. No publication, deployment or hardware installation.
R3 replaces the slot A updater in the 1.3.10 starting images to bound memory use.
Both rebuilt rescue templates have new signatures. Signed 1.3.19 updates are unchanged.
The index needs its own detached bootstrap signature. Prior image tests are
summarized in Rescue-validation.json. Physical ARM64 qualification remains pending.
''')
write(work/'evidence/Rescue-validation.json',dict(architectures=proof,audit_sha256=anchors))
write(work/'inventory/source-inventory.json',dict(prior_index_sha256=ip,prior_cms_sha256=cp,
    installer_version='1.3.10',update_version='1.3.19',architectures=inv,
    update_signing_request_sha256=parent['update_signing_request_sha256'],rescue_signing_request_sha256=request_id,
    recovery_source_sha256=parent['recovery_source_sha256'],rebuild='Bound slot A updater memory. New signed rescue templates and unchanged signed update bundles.'))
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
need(not os.path.lexists(r3),'destination')
work.rename(r3)
package_receipt(arch=arch,index=sha(r3/idx.name),checksums=sha(r3/'SHA256SUMS'),audits=anchors,
                stamps={k:stable(r3/k) for k in [*checks,'SHA256SUMS']})
print('Frozen. Pending independent readback',checks[idx.name])
