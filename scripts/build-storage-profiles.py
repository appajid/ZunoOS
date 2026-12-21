"""Build native Linux rescue utilities in the project's offline Debian compiler VM."""
import os
import runpy
import shutil
import subprocess
import sys
from pathlib import Path

tools = Path(__file__).resolve().parent
repo = tools.parent
vm = runpy.run_path(str(tools/'qualify-e530-usb-rescue.py'))
builder = vm['builder']
bulk = Path('/Volumes/Seagate/ZunoOS-storage-profiles-r1')
reports = (repo/'build/storage-profiles-r1').resolve()


def build(attempt, *, modules=('installer','rescue','provisioning'), recipe='compile-storage-profiles.sh'):
    os.umask(0o077)
    stage = bulk / ('build-'+attempt)
    stage.mkdir()
    source = stage/'source'
    source.mkdir()
    for module in modules:
        shutil.copytree(repo/module, source/module, ignore=shutil.ignore_patterns('target'))
    shutil.copyfile(tools/recipe,source/'compile.sh')
    out = stage/'bin'
    out.mkdir()
    overlay = stage/'compiler.qcow2'
    subprocess.run(['qemu-img','create','-q','-f','qcow2','-F','qcow2','-b',
        builder['workspace']/'.zuno-active-vm/nova-builder-overlay2.qcow2',overlay], check=True)
    args=['qemu-system-aarch64','-machine','virt,accel=hvf','-cpu','host','-m','3072','-smp','4',
          '-nic','none','-monitor','none','-nographic','-kernel',builder['work']/'m3-builder-vmlinuz',
          '-initrd',builder['work']/'m3-builder-initrd.img','-append',
          'root=/dev/vda1 rw console=ttyAMA0 init=/bin/bash loglevel=3','-drive',f'file={overlay},format=qcow2,if=virtio']
    for tag, path, flags in [('src',source,',readonly=on'),('out',out,'')]:
        args.extend(['-virtfs',f'local,path={path},mount_tag={tag},security_model=none{flags}'])
    log=reports/f'build-{attempt}.log'
    def compile(guest):
        vm['until'](guest,log,b'root@',120)
        vm['send'](guest,"stty -echo; echo COMPILER_''READY")
        vm['until'](guest,log,b'COMPILER_READY',20)
        vm['send'](guest,'mount -t proc proc /proc; mount -t sysfs sysfs /sys; mkdir -p /src /out; mount -t 9p -o ro,trans=virtio src /src && mount -t 9p -o trans=virtio out /out && bash /src/compile.sh && echo COMPILATION_OK || echo ASSEMBLY_FAILED_$?')
        vm['until'](guest,log,b'COMPILATION_OK',600)
        vm['send'](guest,'sync; /sbin/poweroff -f')
        guest.wait(timeout=30)
    vm['session'](args,log,compile)

if __name__=='__main__':
    build(sys.argv[1])
