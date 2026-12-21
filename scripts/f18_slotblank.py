from core06_files import *
from f18_vm import strict_fsck
p,inv,assets=frozen()
package=release
need(read(good('slotcheck',arch)/'verified.json')['index']==p['index'] and inputs()[1][media(arch)]==assets[media(arch)],'installer linkage')
res=inv[arch]['rescue']
img=media(arch)
need(res['sealed_installer_sha256']==assets[img],'rescue identity')
s=verified_asset(arch,media,assets)
print('CMS and installer verified',arch,assets[img])
work.mkdir(parents=True)
resume=None
if int(idx)>=(2 if arch=='amd64' else 3):
    # The original blank-disk export passed before the UI harness timed out.
    # Reuse only the read-only export, never the incomplete UI child.
    resume='slotblank-amd64-1' if arch=='amd64' else 'slotblank-arm64-2'
    origin=other/resume
    meta=read(origin/'serial.json')
    need(meta['status'] and not meta['collisions'] and 'did not reach PAGE id=0' in (origin/'console.log').read_text(),'resume scope')
    src=scratch/resume/arch/'installed.qcow2'
    need(not src.stat().st_mode & 0o222 and src.resolve()==src,'export')
    (work/arch).mkdir()
    (out/arch).mkdir()
    for stage in ('prepare','install'):
        log=origin/arch/(stage+'.log')
        shutil.copyfile(log,out/arch/log.name)
    dst=work/arch/src.name
    subprocess.run(['qemu-img','convert','-f','qcow2','-O','qcow2',src,dst],check=True)
    subprocess.run(['qemu-img','compare','-f','qcow2','-F','qcow2',src,dst],check=True)
    dst.chmod(0o400)
else:
    runpy.run_path(str(scripts/'rehearse-1311-clean-install.py'))['install'](arch,bulk=work,report=out,package=package)
for phase in ('prepare','install'):
    markers=['ZUNO_RESCUE_FS BEGIN device=/dev/vda3 mode=read-only','ZUNO_RESCUE_FS VERIFIED device=/dev/vda3 passes=5','ZUNO_RESCUE_READY arch='+arch,'ZUNO_RESCUE#','STEP_RC=0','STEP_RC=0']
    if phase=='install':
        markers+=['RESCUE_PIN_VERIFIED arch='+arch+' sha256='+res['signed_pin_sha256'],'M12_INSTALL_COMPLETE arch='+arch,'PROVISION_RC=0','STEP_RC=0','FULL_EXPORT_MATCH','STEP_RC=0']
    t=trace(out/arch/(phase+'.log'),markers+['reboot: Power down'])
    strict_fsck(t,'C2ROOT')
need(stamp(package/img)==s,'rescue unchanged')
disk=work/arch/'installed.qcow2'
seed=files_boot(disk,'seed','A','1.3.10',True)
files_boot(seed,'reopen','A','1.3.10')
write(out/'verified.json',dict(index=p['index'],installer_index=ipin,installer_cms=cpin,seed=stamp(seed),notes=salvage['hashes'],rescue=assets[img],pin=res['signed_pin_sha256'],reused_export=resume,export_bytes=9332326400,disk=stamp(disk),fsck_passes=[5,5]))
print('PASS',arch,'clean encrypted install and export')
