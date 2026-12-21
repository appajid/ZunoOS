"""Execute the complete offline installer, then boot an ordinary uninstrumented child."""
from core06_files import *
from core06_r2 import *
b,img=built()
need(result('test')['rescue']==result('guard')['rescue']==b['sha256'],'recovery evidence')
inv,_=parent_info()
pin=inv[arch]['rescue']['signed_pin_sha256']
work.mkdir()
src=work/'source'
(src/media(arch)).parent.mkdir(parents=True)
(src/media(arch)).symlink_to(img)
runpy.run_path(str(scripts/'rehearse-1311-clean-install.py'))['install'](arch,bulk=work,report=out,package=src)
logs={}
for name in ('prepare','install'):
    path=out/arch/(name+'.log')
    markers=['ZUNO_RESCUE_FS BEGIN device=/dev/vda3 mode=read-only','ZUNO_RESCUE_FS VERIFIED device=/dev/vda3 passes=5',
             'ZUNO_RESCUE_READY arch='+arch,'ZUNO_RESCUE#','STEP_RC=0','STEP_RC=0']
    if name=='install':
        markers+=['RESCUE_PIN_VERIFIED arch='+arch+' sha256='+pin,'M12_INSTALL_COMPLETE arch='+arch,'PROVISION_RC=0',
                  'ZUNO_RESCUE BINDING_CREATED sha256=','state_bytes=6979321856','STEP_RC=0','FULL_EXPORT_MATCH','STEP_RC=0']
    t=trace(path,markers+['reboot: Power down'])
    strict_fsck(t,'C2ROOT')
    need('ZUNO_RESCUE REFUSED' not in t,'no implicit retry')
    logs[name]=sha(path)
binding,=re.findall(r'BINDING_CREATED sha256=([a-f0-9]{64})',t)
need(binding+'  installed.binding' in t,'binding readback')
print('PASS',arch,'blank provisioning, recovery binding and complete export')
disk=work/arch/'installed.qcow2'
seed=files_boot(disk,'seed','A','1.3.10',True)
cold=files_boot(seed,'cold','A','1.3.10')
for disk in (disk,seed,cold):subprocess.run(['qemu-img','check','-q','-f','qcow2',disk],check=True)
need(stamp(img)==b['stamp'],'image unchanged')
write(out/'verified.json',dict(arch=arch,rescue=b['sha256'],binding=binding,logs=logs,export_bytes=9332326400,
   desktop='1.3.10 A',notes=list(notes),cold=stamp(cold)))
print('PASS',arch,'two ordinary A boots, login and both file previews')
