"""End-to-end checks on each rebuilt rescue disk. No test binary injection."""
from core06_r5 import *
build,b=job5('make',arch)
package=scratch/build.name
img=media(arch)
res=records[arch]['rescue']
pin=res['signed_pin_sha256']
need(str(package/img)==b['file'] and b['binary']==sha(binary(arch)) and b['template']==res['template_sha256']
    and sha(build/'assembly.log')==b['assembly'] and stable(package/img)==b['stamp'] and measure(package/img)==b['media'],'R5 disk')
work.mkdir()
runner=runpy.run_path(str(scripts/'rehearse-1311-clean-install.py'))
api=runner['support']
prompt=api['prompt']
def attest(g):
    prompt(g)
    api['check'](g,'test "$(blockdev --getro /dev/vda)" = 1; test "$(findmnt -n -o SOURCE /)" = /dev/vda3; '
        f'echo "{b["binary"]}  /usr/bin/zuno-install" | sha256sum -c -; '
        f'echo "{res["binding_tool_sha256"]}  /usr/bin/zuno-rescue" | sha256sum -c -; '
        f'echo "{res["cms_sha256"]}  /etc/zunoos/install-source.pin.cms" | sha256sum -c -; echo R5_INSTALLER_CHECKED')
api['prompt']=attest
print('Read-only R5 rescue',arch,b['media']['sha256'])
runner['install'](arch,bulk=work,report=out,package=package)
logs={}

for name in ('prepare','install'):
    path=out/arch/(name+'.log')
    markers=['ZUNO_RESCUE_FS BEGIN device=/dev/vda3 mode=read-only','ZUNO_RESCUE_FS VERIFIED device=/dev/vda3 passes=5',
             'ZUNO_RESCUE_READY arch='+arch,'ZUNO_RESCUE#','/usr/bin/zuno-install: OK','R5_INSTALLER_CHECKED','STEP_RC=0','STEP_RC=0','STEP_RC=0']
    if name=='install':
        markers+=['RESCUE_PIN_VERIFIED arch='+arch+' sha256='+pin,'M12_INSTALL_PHASE copy_verified','M12_BOOT_UUID_STAGED','M12_BOOT_UUID_VERIFIED waits=','M12_INSTALL_COMPLETE arch='+arch,'PROVISION_RC=0',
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
need(stable(package/img)==b["stamp"],'immutable installer')
starting=hash_root(cold,work/arch,2**30,'A')
need(starting['partition_sha256']==res['slot_a_partition_sha256'],'installed A')
waits,=re.findall(r'M12_BOOT_UUID_VERIFIED waits=(\d+)',t)
need(int(waits)<=80 and t.count('M12_BOOT_UUID_STAGED')==1 and 'M12_INSTALL_REFUSED' not in t,'one verified change')
for view in ('seed','cold'):
    path=out/arch/view/'boot.log'
    raw=trace(path,['GRUB_SELECT slot=A','ZUNO_ROOT VERIFIED slot=A bytes=1073741824 sha256='+res['slot_a_partition_sha256'],
                    'Running /scripts/local-bottom','M12_ENCRYPTED_STATE_UNLOCKED','HEALTHY slot=A','LOGIN_ACTIVE','reboot: Power down'])
    need(not re.search('fsck.squashfs|ZUNO_ROOT REFUSED|ZUNO_ROOT BLOCKED|SQUASHFS error|oom-kill|worker query timed out',raw),'boot health')
    logs[view]=sha(path)
finish5(initial_A=starting,binding=binding,logs=logs,install=logs['install'],export_bytes=9332326400,pin=pin,
        desktop='1.3.10 A',notes=salvage['hashes'],disk=stable(cold),fresh=True,fsck_passes=[5,5],build=build.name,
        uuid_verified=True,waits=int(waits),binary=b['binary'],image=b['media']['sha256'])
print('PASS',arch,'R5 UUID staging, recovery binding, cold Files and installed root')
