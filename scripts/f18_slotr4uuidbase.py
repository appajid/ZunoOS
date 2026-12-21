"""Recheck the failed provisioning workspace in a new copy-on-write child only."""
from core06_r4_live import *
need(arch=='amd64','x86 failure only')
failed=other/'slotr4liveclean-amd64-1'
err=failed/arch/'install.log'
msg='M12_INSTALL_REFUSED /usr/sbin/tune2fs failed (exit status: 1)'
need(read(failed/'serial.json')['status']==1 and msg in err.read_text()
     and 'M12_INSTALL_COMPLETE' not in err.read_text(),'failure record')
src=scratch/failed.name/arch/'workspace.qcow2'
need(src.resolve()==src and src.is_file(),'retained source')
original=stamp(src)
h=sha(src)
proof=read(good('slotr4liveprobe',arch)/'verified.json')
need(h==proof['source_sha256'] and sha(err)==proof['original_log'],'preserved workspace')
s=asset(img)
work.mkdir()
child=work/'diagnostic.qcow2'
subprocess.run(['qemu-img','create','-q','-f','qcow2','-F','qcow2','-b',src,child],check=True)
data=json.loads(subprocess.check_output(['qemu-img','info','--output=json',child]))
need(data['full-backing-filename']==str(src) and data['virtual-size']==16*2**30,'fresh child')
api=runpy.run_path(str(scripts/'storage-profile-rescue.py'))
log=out/'probe.log'
with tempfile.TemporaryDirectory(dir=sea) as tmp:
    g=api['Guest'](arch,package/img,log,Path(tmp),api['disk_args'](child,'qcow2','tester-work'),readonly=True,prioritize_os_disk=True)
    try:
        api['prompt'](g)
        check=api['check']
        check(g,'test "$(blockdev --getro /dev/vda)" = 1; test "$(cat /sys/block/vdb/serial)" = tester-work; test "$(findmnt -rn -o SOURCE /work)" = /dev/vdb; test ! -e /work/installed.img; test -f /work/installed.img.partial; test ! -L /work/installed.img.partial')
        check(g,'modprobe loop; modprobe dm_crypt')
        check(g,'exec 8<>/work/installed.img.partial; f=/proc/self/fd/8; i=0; while test "$i" -lt 32; do i=$((i+1)); l=$(losetup --find --show --partscan "$f"); p=${l}p3; if LC_ALL=C /usr/sbin/tune2fs -U random "$p" </dev/null; then echo BASE_OK_$i; else rc=$?; echo BASE_FAIL_$i rc=$rc; ls -l "$p" || true; break; fi; losetup -d "$l"; done; if test "$i" = 32 && ! test -b "$p"; then l=$(losetup --find --show --partscan "$f"); p=${l}p3; fi; echo "$l" > /run/lastloop',600)
        check(g,'l=$(cat /run/lastloop); p=${l}p3; if ! test -b "$p"; then l=$(losetup --find --show --partscan /work/installed.img.partial); p=${l}p3; fi; test "$(blockdev --getsize64 "$p")" = 67108864; e2fsck -fn "$p"; losetup -d "$l"; sync; echo END_CHECK',180)
        g.shutdown('sync; poweroff -f')
    finally:g.close()
t=trace(log,['ZUNO_RESCUE_FS VERIFIED device=/dev/vda3 passes=5','END_CHECK','reboot: Power down'])
strict_fsck(t,'C2ROOT')
strict_fsck(t.replace('ZUNO_RESCUE# e2fsck ', 'e2fsck '),'ZUNOBOOT')
ok=len(re.findall(r'BASE_OK_[0-9]+',t))
failed_ops=re.findall(r'BASE_FAIL_[0-9]+ rc=[0-9]+',t)
need(ok==32 or len(failed_ops)==1,'probe coverage')
prior=other/'slotr4uuidbase-amd64-2'
t0=(prior/'probe.log').read_text(errors='replace').replace('\r','')
trace(prior/'probe.log',['BASE_OK_5','No such file or directory while trying to open /dev/loop0p3','BASE_FAIL_6 rc=1','/dev/loop0p3','END_CHECK','reboot: Power down'])
strict_fsck(t0.replace('ZUNO_RESCUE# e2fsck ', 'e2fsck '),'ZUNOBOOT')
need('extra diagnostics ZUNOBOOT' in (prior/'console.log').read_text() and not read(prior/'serial.json')['collisions'],'parser failure record')
need(original==stamp(src) and h==sha(src) and s==stable(package/img),'sources')
write(out/'verified.json',dict(arch=arch,candidate=cid,index=ipin,cms=cpin,source=h,prior=proof['original_log'],reproduction=sha(prior/"probe.log"),reproduced_at=6,successes=ok,
    failures=failed_ops,log=sha(log),physical_arm64='pending',release=False))
print('Original command observations',ok,failed_ops)
