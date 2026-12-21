"""Freeze new raw images and their existing signed update bundles. No signature is produced."""
from core06_r2 import *
inv,assets=parent_info()
need(arch=='both' and not os.path.lexists(r2) and shutil.disk_usage(sea).free>12*2**30,'private package path')
work.mkdir()
for name in ('inventory','evidence','docs'):(work/name).mkdir()
stage=scratch/good('slotrbstage','both').name
proof={}
checks={}
for cpu in arches:
    b,img=built(cpu)
    boot,test,guard,install=[result(step,cpu) for step in ('boot','test','guard','install')]
    need(all(v['rescue']==b['sha256'] for v in (boot,test,guard,install)) and test['bindings']==30 and
         test['invalid_refused'] and test['overwrite_refused'] and len(guard['refused'])==5 and
         install['export_bytes']==9332326400 and boot['read_only'] and boot['tool']==b['tool'],'rebuild qualification')
    r=inv[cpu]['rescue']
    need(r['initrd_sha256']==b['initrd'] and boot['template_pin']==r['signed_pin_sha256'] and
         boot['template']==r['template_sha256'] and r['sealed_installer_sha256']==b['prior'],'inherited material')
    r.update(previous_installer_sha256=b['prior'],sealed_installer_sha256=b['sha256'],binding_tool_sha256=b['tool'])
    proof[cpu]=dict(embedded_bindings=test['bindings'],invalid_refused=True,existing_output_refused=True,
        filesystem_refusals=guard['refused'],template_verified=True,export_bytes=install['export_bytes'],desktop=install['desktop'])
    (work/'media'/cpu).mkdir(parents=True)
    for key,source,expected in [(media(cpu),img,b['sha256']),(update(cpu),stage/update(cpu),assets[update(cpu)])]:
        need(source.resolve()==source and not source.stat().st_mode&0o222,'read-only input')
        dest=work/key
        before=stamp(source)
        with dest.open('xb') as w:
            if key==media(cpu):
                h=measure(source,w)['sha256']
            else:
                with source.open('rb') as f: shutil.copyfileobj(f,w,1024**2)
                w.flush();os.fsync(w.fileno())
                h=sha(dest)
        need(stamp(source)==before and h==expected,'copy integrity')
        checks[key]=h
        print('Staged',key,h)
guide='docs/Rescue-operator.txt'
shutil.copyfile(release/guide,work/guide)
need(sha(work/guide)==assets[guide],'guide')
write(work/'docs/Version-and-scope.txt','''ZunoOS Managed Alpha 1.3.19 · QEMU revision 2
Private offline QEMU test package. No publication or physical installation.
Use the matching read-only rescue image to install 1.3.10 on slot A of a blank virtual disk.
The signed 1.3.19 desktop update for that architecture targets slot B.
This revision changes only the rescue binding utility in the rescue filesystem.
The template signatures authenticate the original installation templates.
The release index requires separate offline authentication before release use.
R1 update and rollback results remain separate from R2 installation results.
Physical ARM64 qualification remains pending.
''')
write(work/'evidence/Rescue-validation.json',proof)
write(work/'inventory/source-inventory.json',dict(prior_index_sha256=r1index,prior_cms_sha256=r1cms,
    installer_version='1.3.10',update_version='1.3.19',architectures=inv,update_signing_request_sha256=request,
    recovery_source_sha256=sha(scripts.parent/'rescue/src/main.rs'),rebuild='Replace /usr/bin/zuno-rescue only. Keep signed templates and update bundles.'))
rows=[]
for f in sorted(work.rglob('*')):
    if not f.is_file():continue
    f.chmod(0o400)
    key=f.relative_to(work).as_posix()
    if key not in checks:checks[key]=sha(f)
    a,kind=verify['MEDIA'].get(key,('all','support'))
    rows.append(dict(path=key,arch=a,kind=kind,bytes=f.stat().st_size,sha256=checks[key]))
need(len(rows)==8 and set(verify['MEDIA'])<=checks.keys(),'inventory')
index=work/'release-index.json'
write(index,dict(schema=1,candidate=rid,channel='managed-alpha',version='1.3.19',track='qemu-alpha',enrollment_sha256=enrollment,
        source_inventory_sha256=checks['inventory/source-inventory.json'],artifacts=rows))
checks[index.name]=sha(index)
write(work/'SHA256SUMS',''.join(f'{checks[k]}  {k}\n' for k in sorted(checks)))
for f in (index,work/'SHA256SUMS'):f.chmod(0o400)
need(not os.path.lexists(r2),'destination')
work.rename(r2)
write(out/'verified.json',dict(index=sha(r2/index.name),checksums=sha(r2/'SHA256SUMS'),candidate=rid))
print('Frozen. Pending independent readback',checks[index.name])
