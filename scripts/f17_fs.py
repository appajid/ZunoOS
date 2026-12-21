"""Read-only independent filesystem checks. Must run inside the serial queue."""
from f17_common import *
import shlex
from f17_check_log import validate
def inspect(arch,rescue,digest,out):
    need(os.environ.get('F17_SERIAL')=='1','queue only')
    import fcntl
    with (bulk/'serial.lock').open() as fd:
        try:fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:pass
        else:raise RuntimeError('serial lock missing')
    need('f17_series.py' in subprocess.check_output(['ps','-p',str(os.getppid()),'-o','command='],text=True),'unexpected queue')
    api=runpy.run_path(str(scripts/'qualify-e530-usb-rescue.py'))
    b=api['builder']
    log=out/'independent-fsck.log'
    def stamp():
        st=rescue.stat()
        return st.st_dev,st.st_ino,st.st_size,st.st_mtime_ns,st.st_ctime_ns
    before=stamp()
    cmd=r'''set -e
export LC_ALL=C
mount -t proc proc /proc
mount -t sysfs sysfs /sys
mountpoint -q /dev || mount -t devtmpfs dev /dev
test "$(cat /sys/block/vdb/serial)" = f17-media
test "$(blkid -s TYPE -o value /dev/vdb3)" = ext4
test "$(blkid -s LABEL -o value /dev/vdb3)" = C2ROOT
test "$(blockdev --getro /dev/vdb)" = 1
test "$(blockdev --getro /dev/vdb3)" = 1
if findmnt -rn -S /dev/vdb3; then exit 41; fi
blkid /dev/vdb3
echo F17_UNMOUNTED_READONLY
rc=0
e2fsck -fn /dev/vdb3 || rc=$?
echo F17_OFFLINE_END rc=$rc
test "$rc" = 0
dumpe2fs -h /dev/vdb3 2>/dev/null | grep -E "^Filesystem (state|features)"
mkdir -p /run/inspect
mount -t tmpfs -o size=384m tmpfs /run/inspect
cd /run/inspect
mkdir root
mount -t ext4 -o ro,noload /dev/vdb3 root
grep "^linux " root/boot/grub/grub.cfg | cut -c1-180 || true
sha256sum root/boot/initrd.img
if unmkinitramfs root/boot/initrd.img ir; then
  sed -n '140,181p' ir/scripts/local 2>/dev/null || true
  ls -l ir/sbin ir/usr/sbin/fsck.ext4 ir/usr/sbin/e2fsck 2>/dev/null | head -8
  grep -n -B12 -A5 -F "failed but did not detect errors" ir/*/scripts/functions ir/scripts/functions 2>/dev/null || true
  grep -n -E "fsck .*\\-a|fsck .*\\-p|checkfs |check_toplevel" ir/*/scripts/{functions,local} ir/scripts/{functions,local} 2>/dev/null | head -24
fi
umount root
if findmnt -rn -S /dev/vdb3; then exit 42; fi
test "$(blockdev --getro /dev/vdb3)" = 1
echo F17_RO_UNMOUNTED_AFTER
'''
    def check(proc):
        api['until'](proc,log,b'root@',200)
        api['send'](proc,"stty -echo; echo F17_''READY")
        api['until'](proc,log,b'F17_READY',30)
        import base64
        enc=base64.b64encode(cmd.encode()).decode()
        need(len(enc)<3900,'tty line size')
        api['send'](proc,'echo '+enc+' | base64 -d | bash; echo F17_DONE=$?')
        api['until'](proc,log,b'F17_DONE=',540)
        api['send'](proc,'sync; poweroff -f')
        need(proc.wait(timeout=75)==0,'inspection shutdown')
    with tempfile.TemporaryDirectory(dir=bulk) as t:
        overlay=Path(t)/'inspect.qcow2'
        base=b['workspace']/'.zuno-active-vm/nova-builder-overlay2.qcow2'
        subprocess.run(['qemu-img','create','-q','-f','qcow2','-F','qcow2','-b',base,overlay],check=True)
        args=['qemu-system-aarch64','-machine','virt,accel=hvf','-cpu','host','-smp','2','-m','1024','-nic','none','-monitor','none','-nographic',
              '-kernel',b['work']/'m3-builder-vmlinuz','-initrd',b['work']/'m3-builder-initrd.img',
              '-append','root=/dev/vda1 rw console=ttyAMA0 init=/bin/bash loglevel=3',
              '-drive',f'file={overlay},format=qcow2,if=none,id=inspector','-device','virtio-blk-pci,drive=inspector,bootindex=1',
              '-drive',f'file={rescue},format=raw,readonly=on,if=none,id=suspect','-device','virtio-blk-pci,drive=suspect,serial=f17-media']
        api['session'](args,log,check)
    text=log.read_text(errors='replace').replace('\r','')
    validate(text)
    need(re.search('Filesystem state: +clean',text) and before==stamp(),'state or identity changed')
    save(out/'filesystem.json',dict(media=arch,sha256=digest,inspector='independent ARM64 Linux VM',partition=3,label='C2ROOT',mount_during_check=False,readonly=True,passes=[1,2,3,4,5],fsck=0,logged_source='failed but did not detect errors' in text,log=sha(log)))
    print('Offline checks passed',arch,flush=True)
