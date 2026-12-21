"""Cold boot through the normal R3 GRUB selector, encrypted login and native Files."""
from core06_guard import *
from time import monotonic
parent=tested_base()
a=overlay(parent,folder/'select-a.qcow2')
cmd=r'''set -euo pipefail
mount -t proc proc /proc
mount -t sysfs sysfs /sys
mountpoint -q /dev || mount -t devtmpfs dev /dev
test "$(cat /sys/block/vdb/serial)" = r3-select
test "$(blkid -s LABEL -o value /dev/vdb3)" = ZUNOBOOT
mkdir /run/selection
mount -t ext2 /dev/vdb3 /run/selection
cd /run/selection/grub
grub-editenv grubenv list | grep -Fx 'ORDER=B A'
grub-editenv grubenv set 'ORDER=A B'
grub-editenv grubenv list
cd /
sync
umount /run/selection
'''
t=assemble(cmd,[(a,'qcow2','r3-select')],out/'select.log')
need('ORDER=A B' in t,'operator A selection')
a.chmod(0o400)
lineage(a,parent)
valid={}
for slot,src,version,size in [('B',parent,'1.3.19',ref['size']),('A',a,'1.3.10',2**30)]:
    print(arch,'cold boot',slot)
    start=monotonic()
    disk=files_boot(src,'valid-'+slot,slot,version)
    elapsed=monotonic()-start
    ui=out/arch/('valid-'+slot)
    log=ui/'boot.log'
    text=trace(log,['GRUB_SELECT slot='+slot,f'ZUNO_ROOT BEGIN slot={slot} bytes={size}',
        f"ZUNO_ROOT VERIFIED slot={slot} bytes={size} sha256={ref[slot]}",
        'Running /scripts/local-bottom','M12_BOOT_TRIAL slot='+slot+' try=0','Enter passphrase for ',
        'M12_ENCRYPTED_STATE_UNLOCKED','CONFIRM_MARKED slot='+slot,'HEALTHY slot='+slot,
        'LOGIN_ACTIVE','DOCUMENT_OPEN bytes=24','DOCUMENT_OPEN bytes=22','reboot: Power down'])
    need(text.count('ZUNO_ROOT VERIFIED')==1 and not re.search('fsck.squashfs|ZUNO_ROOT REFUSED|ZUNO_ROOT BLOCKED|oom-kill|HEALTH_FAILED|reboot: Restarting system',text),'boot health')
    valid[slot]=dict(version=version,log=sha(log),disk=stable(disk),workflow_seconds=round(elapsed,2),notes=salvage['hashes'])
need(tested_base()==parent,'preserved')
done(base=parent.parents[1].name,valid=valid)
print('PASS',arch,'both verified before mount, both previews and shutdown')
