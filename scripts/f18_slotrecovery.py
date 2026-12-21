from core06_files import *
from f18_vm import strict_fsck
version='1.3.19'
trial=runpy.run_path(str(scripts/'test-picker-1312-auto-rollback.py'))
packet,inv,assets=frozen()
ipin=packet['index']
package=release
root=scratch
spec=inv[arch]
manifest=spec['update']['manifest_sha256']
prev=good('slotfirst',arch)
clean=good('slotblank',arch)
proof=read(prev/'verified.json')
original=root/prev.name/arch/'first-update.qcow2'
installed=seed_parent()
blank=installed.with_name('installed.qcow2')
need(proof['index']==ipin and proof['clean']==clean.name and proof['manifest']==manifest,'prior receipt')
need(stamp(installed)==read(clean/'verified.json')['seed'],'installer lineage')
lineage(original,installed)
origstamp=stamp(original)
need(origstamp==proof['staged'],'pending B disk')
bundle=package/update(arch)
rescue=package/media(arch)
need(assets[update(arch)]==spec['update']['bundle_sha256']==proof['bundle'],'bundle identity')
trace(prev/arch/'first-update/boot.log',['GRUB_SELECT slot=A','ZUNO_TRUST VERIFIED manifest_sha256='+manifest+' payload_verity=1','ZUNO_UPDATE_UI READY','reboot: Power down'])
print('Verified signed update and clean-install lineage',arch)
media_stamps={fn(arch):verified_asset(arch,fn,assets) for fn in (media,update)}
print('Signed rescue and update rehashed',arch)
folder=work/arch
logs=out/arch
folder.mkdir(parents=True)
logs.mkdir()
def rescue_boot(name,marker):
    t=trace(logs/name,['ZUNO_RESCUE_FS VERIFIED device=/dev/vda3 passes=5','ZUNO_RESCUE_READY arch='+arch,marker,'STEP_RC=0','reboot: Power down'])
    strict_fsck(t,'C2ROOT')
    return t
def read_roots(disk):
    a=hash_root(disk,folder,2**30,'A')
    b=hash_root(disk,folder,spec['root_bytes'],'B')
    need(a==proof['initial_A'] and b==proof['confirmed_B'] and b['prefix_sha256']==spec['root_sha256'],'root readback '+str(disk))
    return dict(A=a,B=b)
def audit(final,parents):
    chain=json.loads(subprocess.check_output(['qemu-img','info','--backing-chain','--output=json',final]))
    expected=[final,*parents,original,installed,blank]
    need([Path(x['filename']).resolve() for x in chain]==expected and all(not p.stat().st_mode & 0o222 for p in expected),'chain')
    for disk in expected:
        if disk.parent==folder:subprocess.run(['qemu-img','check','-q','-f','qcow2',disk],check=True)
    need(stamp(original)==origstamp and stamp(installed)==read(clean/'verified.json')['seed'],'source unchanged')
    need(all(stamp(package/n)==s for n,s in media_stamps.items()),'media unchanged')
    return [str(p) for p in expected]
