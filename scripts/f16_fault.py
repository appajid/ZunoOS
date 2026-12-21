"""Introduce failure of B's desktop only, or remove that single fault after recovery."""
from f16_common import *
mode,job=sys.argv[1:]
disks,logs=paths(mode)
need(job in ('trial','clean'),'job')
stage=get(disks,logs,'stage')
rescue_hash(rescue)
out=logs/(job+'-1')
out.mkdir()
child=disks/(out.name+'.qcow2')
need(not child.exists() and not child.is_symlink(),'new child')
if job=='trial':
    parent=stage
    trial=runpy.run_path(str(scripts/'test-picker-1312-auto-rollback.py'))
    trial['arm_trial']('arm64',stage,child,out,rescue,slot='B')
    need('SIGNED_B_TRIAL_SESSION_FAULT_ARMED' in (out/'fixture.log').read_text(errors='replace'),'fault not armed')
else:
    parent=get(disks,logs,'fallback')
    subprocess.run(['qemu-img','create','-q','-f','qcow2','-F','qcow2','-b',parent,child],check=True)
    log=out/'clean.log'
    with tempfile.TemporaryDirectory(dir=disks) as tmp:
        drives=support['disk_args'](child,'qcow2','f16-recovered')+support['disk_args'](stage,'qcow2','f16-original',True)
        g=support['Guest']('arm64',rescue,log,Path(tmp),drives,readonly=True,image_format='raw',prioritize_os_disk=True)
        try:
            support['prompt'](g)
            command=r'''test "$(cat /sys/block/vdb/serial)" = f16-recovered
test "$(cat /sys/block/vdc/serial)" = f16-original
test "$(blockdev --getro /dev/vdc)" = 1
original=$(blkid -t LABEL=ZUNOBOOT -o device /dev/vdc*)
recovered=$(blkid -t LABEL=ZUNOBOOT -o device /dev/vdb*)
test -b "$original"
test -b "$recovered"
mkdir /run/old /run/after
mount -o ro "$original" /run/old
mount "$recovered" /run/after
cd /run/after/grub
grub-editenv grubenv list > /run/selection
cat /run/selection
grep -Fx 'A_OK=1' /run/selection
grep -Fx 'A_TRY=0' /run/selection
test "$(grep -c 'set test_fault=systemd.mask=zuno-session.service' grub.cfg)" = 1
sed '/^  set test_fault=systemd.mask=zuno-session.service$/d;s/ \$test_fault ro rootfstype=/ ro rootfstype=/' grub.cfg >/run/restored
cmp /run/restored /run/old/grub/grub.cfg
cat /run/restored >grub.cfg
sync
cmp grub.cfg /run/old/grub/grub.cfg
sha256sum grub.cfg /run/old/grub/grub.cfg
grub-editenv grubenv list | cmp - /run/selection
cd /
umount /run/after
umount /run/old
echo F16_ORIGINAL_GRUB_RESTORED_SELECTION_UNCHANGED'''
            support['check'](g,command.replace('\n','; '),timeout=120)
            g.shutdown('poweroff -f')
        finally:g.close()
    child.chmod(0o400)
    need('F16_ORIGINAL_GRUB_RESTORED_SELECTION_UNCHANGED' in log.read_text(errors='replace'),'GRUB restoration')
save(out/'result.json',dict(mode=mode,parent=parent.name,disk=disk_check(child,parent)))
print(job,'PASS',mode)
