from f18_common import *
import base64
def strict_fsck(text,label):
    lines=text.replace('\r','').splitlines()
    ends=[i for i,s in enumerate(lines) if s.startswith(label+': ')]
    need(len(ends)==1,'filesystem summary '+label)
    i=ends[0]
    need(i>=6 and re.fullmatch(r'e2fsck 1\.[0-9.]+ \([0-9]+-[A-Za-z]+-[0-9]{4}\)',lines[i-6]),'extra diagnostics '+label)
    need(lines[i-5:i]==['Pass '+str(j)+': Checking '+part for j,part in enumerate(
        ['inodes, blocks, and sizes','directory structure','directory connectivity','reference counts','group summary information'],1)],'passes '+label)
    need(re.fullmatch(label+r': \d+/\d+ files \([0-9.]+% non-contiguous\), \d+/\d+ blocks',lines[i]),'summary '+label)
def assemble(cmd,targets,log,*,export=None):
    api=runpy.run_path(str(scripts/'qualify-e530-usb-rescue.py'))
    b=api['builder']
    encoded=base64.b64encode(cmd.encode()).decode()
    def run(p):
        api['until'](p,log,b'root@',200)
        send=lambda s:api['send'](p,s)
        send("stty -echo; echo F18_''READY")
        api['until'](p,log,b'F18_READY',30)
        send("base64 -d <<'F18_END' | bash")
        for i in range(0,len(encoded),256):send(encoded[i:i+256])
        send('F18_END')
        send('echo F18_BUILD_RC=$?')
        api['until'](p,log,b'F18_BUILD_RC=',650)
        send('sync; poweroff -f')
        need(p.wait(timeout=90)==0,'builder shutdown')
    with tempfile.TemporaryDirectory(dir=scratch) as temp:
        disk=Path(temp)/'private.qcow2'
        base=b['workspace']/'.zuno-active-vm/nova-builder-overlay2.qcow2'
        subprocess.run(['qemu-img','create','-q','-f','qcow2','-F','qcow2','-b',base,disk],check=True)
        args=['qemu-system-aarch64','-machine','virt,accel=hvf','-cpu','host','-smp','2','-m','2048','-nic','none','-monitor','none','-nographic',
              '-kernel',b['work']/'m3-builder-vmlinuz','-initrd',b['work']/'m3-builder-initrd.img',
              '-append','root=/dev/vda1 rw console=ttyAMA0 init=/bin/bash loglevel=3',
              '-drive',f'file={disk},format=qcow2,if=none,id=assembly','-device','virtio-blk-pci,drive=assembly,bootindex=1']
        for i,(child,fmt,serial) in enumerate(targets):
            need(child.resolve()==child and child.is_relative_to(scratch) and child.is_file() and child.stat().st_nlink==1,'builder target')
            args+=['-drive',f'file={child},format={fmt},if=none,id=d{i}','-device',f'virtio-blk-pci,drive=d{i},serial={serial}']
        if export is not None:
            need(task.startswith(('slotbuild-','slotmemfix-')) and export==scratch/task/'artifacts' and export.resolve()==export and
                 export.is_dir() and not any(export.iterdir()),'empty candidate export')
            args[args.index('-m')+1]='3072'
            args+=['-virtfs',f'local,path={export},mount_tag=out,security_model=none']
        api['session'](args,log,run)
    trace=log.read_text(errors='replace').replace('\r','')
    need('F18_BUILD_RC=0' in trace.splitlines() and 'reboot: Power down' in trace and 'Kernel panic' not in trace,'builder log')
    return trace
