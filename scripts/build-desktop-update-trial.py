"""Build both native components in an isolated offline compiler, for one trial disk."""
import argparse
import os
from pathlib import Path
import runpy
import subprocess

scripts=Path(__file__).resolve().parent
repo=scripts.parent
bulk=Path('/Volumes/Seagate/ZunoOS-desktop-update-r1')
report=(repo/'build/desktop-update-r1').resolve()
support=runpy.run_path(str(scripts/'qualify-e530-usb-rescue.py'))


def build(arch, attempt):
    os.umask(0o077)
    out=bulk/arch/attempt
    out.mkdir(parents=True)
    logdir=report/arch/attempt
    logdir.mkdir(parents=True)
    log=logdir/'build.log'
    builder=support['builder']
    system=Path('/Volumes/Seagate/ZunoOS-1311-tester-rehearsal-r1')/arch/'installed.qcow2'
    if system.stat().st_mode & 0o222:
        raise ValueError('Expected a frozen installation')
    for source,name in [(system,'trial'),(builder['workspace']/'.zuno-active-vm/nova-builder-overlay2.qcow2','compiler')]:
        subprocess.run(['qemu-img','create','-q','-f','qcow2','-F','qcow2','-b',source,out/(name+'.qcow2')],check=True)
    rootout=out/'root'
    rootout.mkdir()
    args=['qemu-system-aarch64','-machine','virt,accel=hvf','-cpu','host','-m','3584','-smp','4',
          '-kernel',builder['work']/'m3-builder-vmlinuz','-initrd',builder['work']/'m3-builder-initrd.img',
          '-append','root=/dev/vda1 rw console=ttyAMA0 init=/bin/bash loglevel=3','-nographic','-monitor','none','-nic','none',
          '-drive',f'file={out}/compiler.qcow2,format=qcow2,if=none,id=compiler','-device','virtio-blk-pci,drive=compiler,bootindex=1',
          '-drive',f'file={out}/trial.qcow2,format=qcow2,if=none,id=trial','-device','virtio-blk-pci,drive=trial,serial=desktop-trial',
          '-virtfs',f'local,path={repo},mount_tag=src,security_model=none,readonly=on',
          '-virtfs',f'local,path={rootout},mount_tag=out,security_model=none']
    def compile(g):
        support['until'](g,log,b'root@',150)
        support['send'](g,"stty -echo; echo COMPILER_''READY")
        support['until'](g,log,b'COMPILER_READY',30)
        support['send'](g,f'mount -t proc proc /proc && mount -t sysfs sysfs /sys && mkdir -p /src /out && mount -t 9p -o ro,trans=virtio src /src && mount -t 9p -o trans=virtio out /out && bash /src/scripts/build-desktop-update-trial.sh {arch} && echo COMPILATION_OK || echo ASSEMBLY_FAILED_$?')
        support['until'](g,log,b'COMPILATION_OK',3600)
        support['send'](g,'sync; poweroff -f')
        if g.wait(timeout=60): raise RuntimeError('Compiler shutdown')
    support['session'](args,log,compile)
    (out/'trial.qcow2').chmod(0o400)

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('arch',choices=['amd64','arm64'])
    p.add_argument('attempt')
    build(**vars(p.parse_args()))
