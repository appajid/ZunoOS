"""Verify the signed R2 pending disk and its exact clean-install backing chain."""
from core06_signed_r2 import *
version='1.3.19'
trial=runpy.run_path(str(scripts/'test-picker-1312-auto-rollback.py'))
prev,proof,_=previous_run('picker','read-files')
clean,install,installed=previous_run('clean','cold')
original=scratch/prev.name/arch/'first-update.qcow2'
seed=installed.with_name('seed.qcow2')
blank=installed.with_name('installed.qcow2')
need(proof['parent']==clean.name and proof['binding']==install['binding'] and install['fresh'] and
     proof['manifest']==manifest and proof['bundle']==assets[bundle] and proof['notes']==install['notes']==salvage['hashes'],'signed picker source')
origstamp=stamp(original)
need(origstamp==proof['staged'] and original.resolve()==original,'pending B')
lineage(original,installed)
lineage(installed,seed)
lineage(seed,blank)
source_disks=[original,installed,seed,blank]
source_stamps=[stamp(p) for p in source_disks]
trace(prev/arch/'first-update/boot.log',['GRUB_SELECT slot=A','ZUNO_TRUST VERIFIED manifest_sha256='+manifest+' payload_verity=1','ZUNO_UPDATE_UI READY','reboot: Power down'])
print('Signed R2 and original pre-boot B lineage verified',arch)
media_stamps={n:asset(n) for n in (img,bundle)}
print('Verified R2 rescue and update hashes',arch)
rescue=package/img
bundle_path=package/bundle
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
    b=hash_root(disk,folder,record['root_bytes'],'B')
    need(a==proof['initial_A'] and b==proof['confirmed_B'] and b['prefix_sha256']==record['root_sha256'],'signed root readback '+str(disk))
    return dict(A=a,B=b)
def audit(final,parents):
    chain=json.loads(subprocess.check_output(['qemu-img','info','--backing-chain','--output=json',final]))
    expected=[final,*parents,*source_disks]
    need([Path(x['filename']).resolve() for x in chain]==expected and all(not p.stat().st_mode & 0o222 for p in expected),'chain')
    for disk in expected:
        if disk.parent==folder:subprocess.run(['qemu-img','check','-q','-f','qcow2',disk],check=True)
    need([stamp(p) for p in source_disks]==source_stamps,'source unchanged')
    need(all(stamp(package/n)==s for n,s in media_stamps.items()),'media unchanged')
    return [str(p) for p in expected]
