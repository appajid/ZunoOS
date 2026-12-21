from f18_trial import *
from f18_vm import strict_fsck
inv,assets=inputs()
res=inv[arch]['rescue']
img=media(arch)
need(res['sealed_installer_sha256']==assets[img],'rescue identity')
s=source(img,assets)
print('CMS and installer verified',arch,assets[img])
work.mkdir(parents=True)
runpy.run_path(str(scripts/'rehearse-1311-clean-install.py'))['install'](arch,bulk=work,report=out,package=package)
for phase in ('prepare','install'):
    markers=['ZUNO_RESCUE_FS BEGIN device=/dev/vda3 mode=read-only','ZUNO_RESCUE_FS VERIFIED device=/dev/vda3 passes=5','ZUNO_RESCUE_READY arch='+arch,'ZUNO_RESCUE#','STEP_RC=0','STEP_RC=0']
    if phase=='install':
        markers+=['RESCUE_PIN_VERIFIED arch='+arch+' sha256='+res['signed_pin_sha256'],'M12_INSTALL_COMPLETE arch='+arch,'PROVISION_RC=0','STEP_RC=0','FULL_EXPORT_MATCH','STEP_RC=0']
    t=trace(out/arch/(phase+'.log'),markers+['reboot: Power down'])
    strict_fsck(t,'C2ROOT')
need(stamp(package/img)==s,'rescue unchanged')
disk=work/arch/'installed.qcow2'
write(out/'verified.json',dict(index=ipin,cms=cpin,rescue=assets[img],pin=res['signed_pin_sha256'],export_bytes=9332326400,disk=stamp(disk),fsck_passes=[5,5]))
print('PASS',arch,'clean encrypted install and export')
