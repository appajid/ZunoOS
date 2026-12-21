"""Evaluate GRUB's gzip loader on a disposable child. Not a candidate."""
from core06_guard import *
from time import monotonic
need(arch=='arm64','arm64 only')
Guest=runpy.run_path(str(scripts/'run-managed-alpha-qemu.py'))['Guest']
active=overlay(tested_base(),folder/'compact.qcow2')
cmd=r'''set -euo pipefail
mount -t proc proc /proc
mount -t sysfs sysfs /sys
mountpoint -q /dev || mount -t devtmpfs dev /dev
test "$(cat /sys/block/vdb/serial)" = compact
test "$(blkid -s LABEL -o value /dev/vdb3)" = ZUNOBOOT
mkdir /run/boot
mount -t ext2 /dev/vdb3 /run/boot
cd /run/boot
df -k .
find grub -name '*gzio*'
sha256sum zuno-guard-kernel
gzip -n -6 -c zuno-guard-kernel >/run/test.gz
gzip -dc /run/test.gz | cmp - zuno-guard-kernel
cp /run/test.gz zuno-guard-kernel
sed -i '/^linux /i insmod gzio' grub/grub.cfg
sha256sum zuno-guard-kernel
sync
df -k .
cd /
umount /run/boot
e2fsck -fn /dev/vdb3
'''
t=assemble(cmd,[(active,'qcow2','compact')],out/'assembly.log')
strict_fsck(t,'ZUNOBOOT')
print(t[-850:])
log=out/'loader.log'
def probe():
    dev=['-device','virtio-gpu-pci,xres=1024,yres=768','-device','qemu-xhci','-device','usb-kbd','-device','usb-tablet']
    start=monotonic()
    with tempfile.TemporaryDirectory(dir=folder) as td:
        tmp=Path(td)
        if arch=='arm64':
            dtb=tmp/'qemu.dtb'
            runpy.run_path(str(scripts/'prepare-arm64-uefi-rtc-dtb.py'))['prepare_dtb'](dtb)
            dev+=['-dtb',str(dtb)]
        g=Guest(arch,active,log,tmp,dev,image_format='qcow2',arm_device_tree=arch=='arm64',
                prioritize_os_disk=True,memory_mib=2048)
        try:
            g.wait('GRUB_SELECT slot=B',timeout=80)
            g.wait('ZUNO_ROOT VERIFIED slot=B bytes='+str(ref['size'])+' sha256='+ref['B'],timeout=65)
        finally:g.close()
probe()
done(probe=sha(log))
print('PASS gzip')
