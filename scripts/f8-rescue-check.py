"""Read the ARM64 rescue filesystem offline after a read-only initramfs fsck warning."""
from pathlib import Path
import hashlib,json,os,runpy,shlex,subprocess,sys,tempfile
os.umask(0o077)
scripts=Path(__file__).resolve().parent
bulk=Path('/Volumes/Seagate/ZunoOS-f8-r1')
hd=Path('/Volumes/Macintosh HD2/ZunoOS/build/f8-r1')
if not (bulk.parent.is_mount() and hd.parents[2].is_mount() and sys.argv[1].isdigit()):
    raise ValueError('Check mounts and use a new test number')
rescue=bulk.parent/'ZunoOS-managed-alpha-1.3.16-qemu-r1/media/arm64/managed-alpha-rescue.img'
pin='147b29f6da09514cc3609376677858e4bc27fdbf04d81fc36342ddcef4774789'
def stamp():
    s=rescue.stat()
    return s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns
frozen=stamp()
with rescue.open('rb') as f:
    if hashlib.file_digest(f,'sha256').hexdigest()!=pin or rescue.stat().st_mode&0o222:raise ValueError('Rescue changed')
support=runpy.run_path(str(scripts/'qualify-e530-usb-rescue.py'))
builder=support['builder']
out=hd/('rescue-check-'+sys.argv[1])
out.mkdir()
log=out/'check.log'
def check(g):
    support['until'](g,log,b'root@',180)
    support['send'](g,"stty -echo; echo FS_''READY")
    support['until'](g,log,b'FS_READY',30)
    cmd=('mount -t proc proc /proc; mount -t sysfs sysfs /sys; mountpoint -q /dev || mount -t devtmpfs dev /dev; '
         'test "$(cat /sys/block/vdb/serial)" = f8-rescue; test "$(blockdev --getro /dev/vdb3)" = 1; '
         'test "$(blkid -s TYPE -o value /dev/vdb3)" = ext4; '
         'if findmnt -n -S /dev/vdb3; then exit 1; fi; echo RESCUE_EXT4_UNMOUNTED_RO; e2fsck -fn /dev/vdb3')
    support['send'](g,'bash -ec '+shlex.quote(cmd)+'; echo FS_RESULT=$?')
    support['until'](g,log,b'FS_RESULT=',360)
    support['send'](g,'sync; poweroff -f')
    if g.wait(timeout=60):raise ValueError('Unexpected guest exit')
with tempfile.TemporaryDirectory(dir=bulk) as tmp:
    overlay=Path(tmp)/'inspector.qcow2'
    subprocess.run(['qemu-img','create','-q','-f','qcow2','-F','qcow2','-b',builder['workspace']/'.zuno-active-vm/nova-builder-overlay2.qcow2',overlay],check=True)
    args=['qemu-system-aarch64','-machine','virt,accel=hvf','-cpu','host','-smp','2','-m','1024','-nic','none',
          '-monitor','none','-nographic','-kernel',builder['work']/'m3-builder-vmlinuz','-initrd',builder['work']/'m3-builder-initrd.img',
          '-append','root=/dev/vda1 rw console=ttyAMA0 init=/bin/bash loglevel=3',
          '-drive',f'file={overlay},format=qcow2,if=none,id=inspector','-device','virtio-blk-pci,drive=inspector,bootindex=1',
          '-drive',f'file={rescue},format=raw,readonly=on,if=none,id=rescue','-device','virtio-blk-pci,drive=rescue,serial=f8-rescue']
    support['session'](args,log,check)
text=log.read_text(errors='replace')
print(text[-800:])
if not ('RESCUE_EXT4_UNMOUNTED_RO' in text and 'Pass 5:' in text and 'FS_RESULT=0' in text.splitlines() and frozen==stamp()):
    raise ValueError('Filesystem check incomplete or failed')
(out/'verified.json').write_text(json.dumps(dict(rescue_sha256=pin,partition=3,mounted=False,read_only=True,check='e2fsck -fn',exit_code=0),indent=2)+'\n')
