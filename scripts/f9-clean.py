"""On a child of the recovered disk, restore only the original GRUB text, keeping actual boot decisions."""
import runpy,subprocess,tempfile
from pathlib import Path
scripts=Path(__file__).resolve().parent
common=runpy.run_path(str(scripts/'f9-arm.py'))
stage,disks,logs,need,read,save,frozen,disk_check,support,rescue=(common[n] for n in
    ('stage','disks','logs','need','read','save','frozen','disk_check','support','rescue'))
source=read(logs/'source.json')
parent=disks/'fallback.qcow2'
frozen(parent,read(logs/'fallback/result.json')['disk'])
frozen(stage,source['staged'])
frozen(rescue,source['rescue'])
child=disks/'clean.qcow2'
need(not child.exists() and not child.is_symlink(),'new child')
subprocess.run(['qemu-img','create','-q','-f','qcow2','-F','qcow2','-b',parent,child],check=True)
log=logs/'clean.log'
with tempfile.TemporaryDirectory(dir=disks) as tmp:
    drives=support['disk_args'](child,'qcow2','f9-recovered')+support['disk_args'](stage,'qcow2','f9-original',True)
    g=support['Guest']('arm64',rescue,log,Path(tmp),drives,readonly=True,image_format='raw',prioritize_os_disk=True)
    try:
        support['prompt'](g)
        command=r'''test "$(cat /sys/block/vdb/serial)" = f9-recovered
test "$(cat /sys/block/vdc/serial)" = f9-original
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
grep -Fx 'B_OK=1' /run/selection
grep -Fx 'B_TRY=0' /run/selection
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
echo F9_ORIGINAL_GRUB_RESTORED_SELECTION_UNCHANGED'''
        support['check'](g,command.replace('\n','; '),timeout=120)
        g.shutdown('poweroff -f')
    finally:g.close()
child.chmod(0o400)
need('F9_ORIGINAL_GRUB_RESTORED_SELECTION_UNCHANGED' in log.read_text(errors='replace'),'GRUB restoration')
save(logs/'clean.json',dict(clean=disk_check(child,parent)))
print('Original GRUB restored, selected state preserved')
