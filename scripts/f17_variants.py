"""Generate private initramfs test overlays. The release image stays read-only."""
from f17_common import *
import base64
modes=('good','status8','missing','incomplete','status4','damaged')
def serial():
    need(os.environ.get('F17_SERIAL')=='1','use f17_series.py')
    import fcntl
    with (bulk/'serial.lock').open() as fd:
        try:fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:pass
        else:raise RuntimeError('missing serialization lock')
    need('f17_series.py' in subprocess.check_output(['ps','-p',str(os.getppid()),'-o','command='],text=True),'unexpected queue')
def build(arch,run):
    serial()
    need(arch in ('amd64','arm64') and run.isdigit(),'parameters')
    folder='variants-'+run
    out=hd/arch/folder
    media=bulk/arch/folder
    out.mkdir()
    media.mkdir()
    rescue=package/'media'/arch/'managed-alpha-rescue.img'
    need(sha(package/'release-index.json')==read(original_hd/'amd64/inputs.json')['index'],'index')
    digest=next(i['sha256'] for i in read(package/'release-index.json')['artifacts'] if i['path']==str(rescue.relative_to(package)))
    frozen(rescue,digest)
    first=rescue.stat()
    guard=scripts.parent/'config/installer/rescue-root-check.sh'
    script=scripts/'f17_fs_build.sh'
    encoded=base64.b64encode(script.read_bytes().replace(b'@GUARD@',base64.b64encode(guard.read_bytes()))).decode()
    api=runpy.run_path(str(scripts/'qualify-e530-usb-rescue.py'))
    b=api['builder']
    log=out/'build.log'
    def work(proc):
        api['until'](proc,log,b'root@',200)
        api['send'](proc,"stty -echo; echo BUILD_''READY")
        api['until'](proc,log,b'BUILD_READY',30)
        api['send'](proc,"base64 -d <<'F17_END' | bash")
        for i in range(0,len(encoded),256):api['send'](proc,encoded[i:i+256])
        api['send'](proc,'F17_END')
        api['send'](proc,'echo F17_BUILD_RC=$?')
        api['until'](proc,log,b'F17_BUILD_RC=',600)
        api['send'](proc,'sync; poweroff -f')
        need(proc.wait(timeout=75)==0,'builder shutdown')
    with tempfile.TemporaryDirectory(dir=media) as t:
        overlay=Path(t)/'builder.qcow2'
        base=b['workspace']/'.zuno-active-vm/nova-builder-overlay2.qcow2'
        subprocess.run(['qemu-img','create','-q','-f','qcow2','-F','qcow2','-b',base,overlay],check=True)
        args=['qemu-system-aarch64','-machine','virt,accel=hvf','-cpu','host','-smp','2','-m','1536','-nic','none','-monitor','none','-nographic',
              '-kernel',b['work']/'m3-builder-vmlinuz','-initrd',b['work']/'m3-builder-initrd.img',
              '-append','root=/dev/vda1 rw console=ttyAMA0 init=/bin/bash loglevel=3',
              '-drive',f'file={overlay},format=qcow2,if=none,id=builder','-device','virtio-blk-pci,drive=builder,bootindex=1']
        for mode in modes:
            child=media/(mode+'.qcow2')
            subprocess.run(['qemu-img','create','-q','-f','qcow2','-F','raw','-b',rescue,child],check=True)
            args+=['-drive',f'file={child},format=qcow2,if=none,id={mode}','-device',f'virtio-blk-pci,drive={mode},serial=f17-{mode}']
        api['session'](args,log,work)
    text=log.read_text(errors='replace')
    print(text[-680:])
    need('F17_BUILD_RC=0' in text.splitlines() and 'F17_REAL_EXT4_INCONSISTENCY' in text and sha(guard) in text,'build failure')
    need(all('F17_VARIANT '+m in text for m in modes),'missing overlay')
    records={}
    for mode in modes:
        child=media/(mode+'.qcow2')
        child.chmod(0o400)
        records[mode]=checkdisk(child,rescue)
    need(first.st_mtime_ns==rescue.stat().st_mtime_ns and first.st_ino==rescue.stat().st_ino,'base modified')
    save(out/'result.json',dict(parent=str(rescue),sha256=digest,guard=sha(guard),builder=sha(script),variants=records,release=False))
if __name__=='__main__':build(*sys.argv[1:])
