"""Gate a private revision on the two-architecture validation records."""
from f18_common import *
from f18_validate import validate
validate()
parent=authenticated()
assets={i['path']:i for i in parent['artifacts']}
source=inventory()
source['prior_index_sha256']=pin
source['rebuild']='Only rescue /boot/initrd.img was repacked. Signed installation templates and RAUC bundles are inherited.'
stage=completed('stage','both')
dev=scratch/stage.name
proof={}
for cpu in arches:
    build=read(completed('build',cpu)/'build.json')
    bootdir=completed('boot',cpu)
    boot=read(bootdir/'verified.json')
    need(stamp(dev/media(cpu))==build['stamp'] and boot['rescue']==build['sha256'] and
         boot['log']==sha(bootdir/'rescue.log') and boot['read_only'] and boot['console'],'boot record')
    negative=completed('check',cpu)
    cases={}
    for mode in ['damaged','missing','incomplete','status4','status8']:
        row=read(negative/(mode+'.json'))
        need(row['parent']==build['sha256'] and not row['console'] and row['poweroff'] and row['test_only']
             and row['trace']==sha(negative/(mode+'.log')),mode)
        cases[mode]=row['observed']
    control=completed('verify',cpu)
    ordinary=read(control/'verified.json')
    need(ordinary['retries']==0 and ordinary['trace']==sha(control/cpu/'desktop/boot.log'),'desktop')
    proof[cpu]=dict(clean_boot=boot,disposable_refusals=cases,unchanged_desktop=ordinary)
    rescue=source['architectures'][cpu]['rescue']
    need(rescue['signed_pin_sha256']==boot['template_pin'] and rescue['sealed_installer_sha256']==build['prior'],'inherited pin')
    rescue['previous_installer_sha256']=rescue.pop('sealed_installer_sha256')
    # Do not inherit installation results from a different raw image.
    for key in ['export_bytes_compared','cross_architecture_pin_refused']:rescue.pop(key,None)
    rescue.update(sealed_installer_sha256=build['sha256'],guard_sha256=build['guard'],initrd_sha256=build['initrd'],template_sha256=boot['template'])
need(not package.exists(),'no prior package')
package.mkdir()
for name in ['docs','evidence','inventory']: (package/name).mkdir()
guide=previous/'docs/Rescue-operator.txt'
need(sha(guide)==assets['docs/Rescue-operator.txt']['sha256'],'operator text')
shutil.copyfile(guide,package/'docs/Rescue-operator.txt')
write(package/'inventory/source-inventory.json',source)
write(package/'evidence/Rescue-validation.json',proof)
write(package/'docs/Version-and-scope.txt','''ZunoOS Managed Alpha 1.3.16 · QEMU revision 2
Private engineering candidate. No physical installation or distribution.
Use the matching read-only rescue disk in an isolated VM. Use BIOS for amd64
and UEFI for arm64. The encrypted desktop template installs 1.3.10 on A.
The existing signed desktop update targets 1.3.16. No apps or runtimes are bundled.
Rescue now checks C2ROOT read-only before mount and stops on an incomplete,
failed or unexpected result. Replace refused media with a verified copy.
The rescue signature authenticates the template pin. Authenticate the full
raw image using the separately signed release index before relying on it.
The operator text is the original embedded reference. Do not expose the
privileged rescue console. Full provisioning and rollback require a separate
signed rehearsal. Physical ARM64 and independent feedback remain pending.
''')
checks={}
for cpu in arches:
    (package/'media'/cpu).mkdir(parents=True)
    for name in [media(cpu),update(cpu)]:
        p=dev/name
        need(p.resolve()==p and not p.stat().st_mode&0o222,'publication input')
        h=hashlib.sha256()
        with p.open('rb') as r,(package/name).open('xb') as w:
            while block:=r.read(2**20):
                h.update(block);w.write(block)
            w.flush();os.fsync(w.fileno())
        checks[name]=h.hexdigest()
        need(checks[name]==(proof[cpu]['clean_boot']['rescue'] if name==media(cpu) else assets[name]['sha256']),'copy source')
        print('Staged',name,checks[name])
rows=[]
for p in sorted(package.rglob('*')):
    if not p.is_file():continue
    p.chmod(0o400)
    name=p.relative_to(package).as_posix()
    if name not in checks:checks[name]=sha(p)
    a,kind=verify['MEDIA'].get(name,('all','support'))
    rows.append(dict(path=name,arch=a,kind=kind,bytes=p.stat().st_size,sha256=checks[name]))
need(set(verify['MEDIA'])<=checks.keys() and len(checks)==8,'artifacts')
doc=dict(schema=1,candidate=candidate,channel='managed-alpha',version='1.3.16',track='qemu-alpha',
         enrollment_sha256=enrollment,source_inventory_sha256=checks['inventory/source-inventory.json'],artifacts=rows)
index=package/'release-index.json'
write(index,doc)
checks[index.name]=sha(index)
write(package/'SHA256SUMS',''.join(f'{checks[k]}  {k}\n' for k in sorted(checks)))
for p in (index,package/'SHA256SUMS'):p.chmod(0o400)
write(out/'pending.json',dict(index=sha(index),checksums=sha(package/'SHA256SUMS'),candidate=candidate))
print('Pending independent guest readback',sha(index))
