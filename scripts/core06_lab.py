"""Offline instrumentation restricted to a fresh child of the 1.3.10 seed."""
from core06_files import *
lab=runpy.run_path(str(scripts/'test-fresh-retention-ab.py'))
gate=runpy.run_path(str(scripts/'run-rc2-trust-gate.py'))
check=lab['support']['check']
passed=gate['passed']
refused=gate['refused']
signed_r2=task.startswith(('slotrbreject-', 'slotrbcut-', 'slotmemprobe-', 'slotmemfix-'))
signed_r3=task.startswith('slotr3memory-')
live_r3=task.startswith(('slotr3livereject-', 'slotr3livecut-'))
if live_r3:
    from core06_r3_live import *
    release=package
    spec=record
    clean,source_receipt,seed=previous_run('clean','cold')
    review=good('slotr3livesummary','both')/'verification.json'
    need(sha(review)=='e42fb672410809401524babbf93984170589cd3e5f537bd140ef90317d274bf0'
         and read(review)['results'][arch]['clean']==source_receipt,'audited R3 parent')
    need(source_receipt['fresh'] and source_receipt['notes']==salvage['hashes']
         and source_receipt['initial_A']['partition_sha256']==meta['partition']
         and source_receipt['signature']==signer['signature'] and source_receipt['pin']==res['signed_pin_sha256'],
         'clean signed R3 source')
    packet=dict(parent=clean.name,binding=source_receipt['binding'],source_disk=source_receipt['disk'],
                expected_notes=source_receipt['notes'],bundle=assets[bundle])
elif signed_r3:
    from core06_signed_r3 import *
    release=package
    spec=record
    clean,source_receipt,seed=previous_run('clean','cold')
    need(source_receipt['fresh'] and source_receipt['notes']==salvage['hashes']
         and source_receipt['initial_A']['partition_sha256']==meta['partition'],'clean R3 source')
    packet=dict(index=ip,cms=cp,parent=clean.name,binding=source_receipt['binding'],rescue=assets[img],
                signature=signer['signature'],bundle=assets[bundle],physical_arm64='pending')
elif signed_r2:
    from core06_signed_r2 import *
    release=package
    spec=record
    clean,source_receipt,seed=previous_run('clean','cold')
    need(source_receipt['fresh'] and source_receipt['notes']==salvage['hashes'],'clean R2 source')
    packet=dict(index=ipin,cms=cpin,parent=clean.name,binding=source_receipt['binding'],rescue=assets[img],
                bundle=assets[bundle],physical_arm64='pending')
else:
    packet,inv,assets=frozen()
    spec=inv[arch]
    seed=seed_parent()
before=stamp(seed)
folder=work/arch
folder.mkdir(parents=True)
logs=out/arch
logs.mkdir()
share=work/'media'
share.mkdir()
originals={}
def fixture(source,name,expected):
    dest=share/name
    originals[source]=stamp(source)
    need(source.resolve()==source and not os.path.lexists(dest),'fixture path')
    result=subprocess.run(['/bin/cp','-c',source,dest],capture_output=True)
    if result.returncode:
        need(not dest.exists(),'clone incomplete')
        shutil.copyfile(source,dest)
    need(dest.stat().st_ino!=source.stat().st_ino and sha(dest)==expected,'fixture '+name)
    dest.chmod(0o400)
    return dest
rescue=release/media(arch)
originals[rescue]=asset(img) if signed_r2 or signed_r3 or live_r3 else verified_asset(arch,media,assets)
(share/rescue.name).symlink_to(rescue)
valid=fixture(release/update(arch),'managed-alpha-update.raucb',assets[update(arch)])
build=good('slotbuild',arch)
art=scratch/build.name/'artifacts'
artifacts=read(build/'verified.json')['artifacts']
def controlled(label,*,parent=None,**hooks):
    source=seed if parent is None else parent
    if parent is not None:
        need(task.startswith('slotmemfix-') and parent==folder/'trial.qcow2' and parent.resolve()==parent
             and not parent.stat().st_mode & 0o222,'disposable variant')
    initial=stamp(source)
    disk=folder/(label+'.qcow2')
    keys=read(scripts.parent/'config/c2-credentials.local.json')[arch]
    lab['control'](arch,source,disk,logs/label,'A',spec['update'],keys,package_media=share,**hooks)
    lineage(disk,source)
    need(stamp(source)==initial,'trial unchanged')
    t=trace(logs/label/'instrument.log',['ZUNO_RESCUE_FS VERIFIED device=/dev/vda3 passes=5','ZUNO_RESCUE_READY arch='+arch,'STEP_RC=0','reboot: Power down'])
    strict_fsck(t,'C2ROOT')
    trace(logs/label/'control.log',['GRUB_SELECT slot=A','HEALTHY slot=A version=1.3.10','GRUB_ORIGINAL_RESTORED'])
    need(stamp(seed)==before and all(stamp(f)==s for f,s in originals.items()),'untouched sources')
    return disk
def record_control(result):
    if live_r3:
        need(result.pop('arch')==arch and stamp(seed)==before and all(stamp(f)==s for f,s in originals.items()),
             'unchanged originals after trial')
        finish(**result)
    else:
        write(out/'verified.json',result)
def note_check(g):
    for fn,h in salvage['hashes'].items():
        check(g,f'echo "{h}  /state/zuno-user/{fn}" | sha256sum -c')
