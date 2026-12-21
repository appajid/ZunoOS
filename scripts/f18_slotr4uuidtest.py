"""Run the patched installer only from temporary guest storage, with read-only R4 media."""
from core06_r4_live import *
import tarfile
build=good('slotr4uuidcompile','both')
b=read(build/'verified.json')
tool=b['tools'][arch]
need(b['cms']==cpin and b['index']==ipin and all(sha(scripts.parent/'installer'/f)==h for f,h in b['sources'].items()),'build and source pins')
binpath=scratch/('build-'+build.name)/'bin'/arch
need(sha(binpath/'zuno-install')==tool['hash'] and sha(binpath/'uuid-check')==tool['probe'],'test tool digests')
if arch=='amd64':
    need(read(good('slotr4uuidtest','arm64')/'verified.json')['build']==build.name,'same build')
s=asset(img)
work.mkdir()
archive=work/'test-only.tar'
with tarfile.open(archive,'x',format=tarfile.USTAR_FORMAT) as tar:
    for name in ['zuno-install','uuid-check']:
        tar.add(binpath/name,arcname=name)
archive.chmod(0o400)
def setup(g,check):
    check(g,'test "$(cat /sys/block/vdd/serial)" = uuid-tools; test "$(blockdev --getro /dev/vdd)" = 1; '
        'mkdir /run/uuid; mount -t tmpfs -o size=8m,mode=700,exec tmpfs /run/uuid; cd /run/uuid; tar xf /dev/vdd; '
        f'echo "{tool["hash"]}  zuno-install" | sha256sum -c -; echo "{tool["probe"]}  uuid-check" | sha256sum -c -; '
        'wc -c /usr/bin/zuno-install; echo TEST_VARIANT_LOADED')
    check(g,'modprobe loop; test ! -e /work/uuid-test.img; cp --sparse=always /payload/install-template.img /work/uuid-test.img; '
        'echo UUID_STRESS_BEGIN; /run/uuid/uuid-check; echo UUID_STRESS_DONE',600)
    check(g,'l=$(losetup --find --show --partscan --read-only /work/uuid-test.img); p=${l}p3; sleep 1; '
        'test "$(blockdev --getro "$p")" = 1; echo UUID_BOOT_FS_BEGIN; e2fsck -fn "$p"; losetup -d "$l"; '
        'mount --bind /run/uuid/zuno-install /usr/bin/zuno-install; '
        f'echo "{tool["hash"]}  /usr/bin/zuno-install" | sha256sum -c -; echo TEST_VARIANT_ACTIVE',180)
pin=res['signed_pin_sha256']
print('R4 read-only with installer variant',arch,tool,flush=True)
runpy.run_path(str(scripts/'rehearse-1311-clean-install.py'))['install'](arch,bulk=work,report=out,package=package,trial=(archive,setup))
logs={}
for name in ('prepare','install'):
    path=out/arch/(name+'.log')
    markers=['ZUNO_RESCUE_FS BEGIN device=/dev/vda3 mode=read-only','ZUNO_RESCUE_FS VERIFIED device=/dev/vda3 passes=5',
             'ZUNO_RESCUE_READY arch='+arch,'ZUNO_RESCUE#','STEP_RC=0','STEP_RC=0']
    if name=='install':
        markers+=['TEST_VARIANT_LOADED','UUID_STRESS_BEGIN','UUID_TEST_OK 32','UUID_STRESS_DONE','/usr/bin/zuno-install: OK','TEST_VARIANT_ACTIVE','RESCUE_PIN_VERIFIED arch='+arch+' sha256='+pin,'M12_BOOT_UUID_VERIFIED waits=','M12_INSTALL_COMPLETE arch='+arch,'PROVISION_RC=0',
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
strict_fsck(t,'ZUNOBOOT')
waits=[int(n) for n in re.findall(r'M12_BOOT_UUID_VERIFIED waits=(\d+)',t)]
need(t.count('M12_BOOT_UUID_STAGED')==33 and len(waits)==33 and max(waits)<=80 and re.findall(r'UUID_TEST_OK (\d+)',t)==[str(i) for i in range(1,33)],'exercises and live installer')
need(not re.search('M12_INSTALL_REFUSED|fsck.squashfs|SQUASHFS error|worker query timed out|oom-kill|ZUNO_ROOT REFUSED|ZUNO_ROOT BLOCKED',t),'installer diagnostics')
installed_bytes=int(re.search(r'(\d+)\s+/usr/bin/zuno-install',t).group(1))
for view in ('seed','cold'):
    check_boot(out/arch/view/'boot.log','A',ref)
need(frozen_r4()==(frozen,pins) and authenticate_r4()==(sig,cpin),'signed inputs unchanged')
transcripts={str(p.relative_to(out)):sha(p) for p in (out/arch).rglob('*.log')}
write(out/'verified.json',dict(candidate=cid,index=ipin,cms=cpin,arch=arch,variant=True,physical_arm64='pending',release=False,
    rescue=assets[img],build=build.name,binary=tool['hash'],original_bytes=installed_bytes,variant_bytes=tool['bytes'],
    initial_A=starting,binding=binding,logs=logs,export_bytes=9332326400,pin=pin,desktop='1.3.10 A',notes=salvage['hashes'],
    disk=stamp(cold),fresh=True,fsck_passes=[5,5],transcripts=transcripts,cycles=32,waits=waits))
print('PASS',arch,'UUIDs verified, fresh install, binding and cold previews',waits)
