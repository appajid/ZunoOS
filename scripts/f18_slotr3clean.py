"""Install only from the candidate rescue with verified template signature onto new virtual disks."""
import sys
if sys.argv[1].startswith('slotr4live'):
    from core06_r4_live import *
elif sys.argv[1].startswith('slotr4'):
    from core06_signed_r4 import *
elif sys.argv[1].startswith('slotr3live'):
    from core06_r3_live import *
else:
    from core06_signed_r3 import *
s=asset(img)
print('candidate rescue',arch,signer['signature'],assets[img])
pin=res['signed_pin_sha256']
work.mkdir()
runpy.run_path(str(scripts/'rehearse-1311-clean-install.py'))['install'](arch,bulk=work,report=out,package=package)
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
for child in (disk,seed,cold):subprocess.run(['qemu-img','check','-q','-f','qcow2',child],check=True)
need(stamp(package/img)==s,'immutable installer')
starting=hash_root(cold,work/arch,2**30,'A')
need(starting['partition_sha256']==meta['partition'],'installed A')
finish(initial_A=starting,binding=binding,logs=logs,export_bytes=9332326400,pin=pin,desktop='1.3.10 A',notes=salvage['hashes'],
       disk=stamp(cold),fresh=True,fsck_passes=[5,5])
print('PASS',arch,'fresh candidate install, recovery binding, A login and cold reopen')
