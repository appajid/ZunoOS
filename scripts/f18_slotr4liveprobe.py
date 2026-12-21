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
        check(g,'modprobe loop; modprobe dm_crypt; f=/work/installed.img.partial; stat -c %s "$f"; l=$(losetup --find --show --partscan "$f"); echo "$l" > /run/probe-loop; test -b "${l}p3"; test "$(blockdev --getsize64 "${l}p3")" = 67108864; echo PARTITION_OK')
        check(g,'p=$(cat /run/probe-loop)p3; e2fsck -fn "$p"; echo BEFORE_OK')
        check(g,'p=$(cat /run/probe-loop)p3; before=$(blkid -p -s UUID -o value "$p"); test -n "$before"; /usr/sbin/tune2fs -U random "$p"; after=$(blkid -p -s UUID -o value "$p"); test -n "$after"; test "$before" != "$after"; echo UUID_CHANGED_CHILD_ONLY; e2fsck -fn "$p"; echo AFTER_OK; losetup -d "$(cat /run/probe-loop)"; sync')
        g.shutdown('sync; poweroff -f')
    finally:g.close()
t=trace(log,['ZUNO_RESCUE_FS VERIFIED device=/dev/vda3 passes=5','PARTITION_OK','BEFORE_OK','UUID_CHANGED_CHILD_ONLY','AFTER_OK','reboot: Power down'])
strict_fsck(t,'C2ROOT')
for start,end in [('PARTITION_OK','BEFORE_OK'),('UUID_CHANGED_CHILD_ONLY','AFTER_OK')]:
    section=t.split(start,1)[1].split(end,1)[0]
    need(re.findall(r'Pass (\d): Checking',section)==list('12345') and not re.search('error|WARNING|Fix[?]|corrupt|UNEXPECTED',section,re.I),'incomplete filesystem check')
need(original==stamp(src) and h==sha(src) and s==stable(package/img),'original workspace and rescue unchanged')
write(out/'verified.json',dict(arch=arch,candidate=cid,index=ipin,cms=cpin,failed=failed.name,error=msg,source_sha256=h,
    source_unchanged=True,fsck_before_after=True,uuid_change_in_child=True,original_stderr_available=False,
    original_log=sha(err),transcript=sha(log),physical_arm64='pending',release=False))
print('Isolated UUID change passed on disposable child. Original failure cause unresolved.')
