"""Run the offline E530 cross-build on a private Seagate compiler overlay."""
import argparse
import os
from pathlib import Path
import runpy
import subprocess
import time

scripts=Path(__file__).resolve().parent
repo=scripts.parent
h=runpy.run_path(str(scripts/'prepare-1310-admission-rescue.py'))
arch_config=h['build']/'desktop-app-integration-r1/r4/amd64/android-kernel'
workspace=repo.parents[1]
work=workspace/'work'


def run(attempt):
    os.umask(0o077)
    out=h['bulk']/f'e530-kernel-{attempt}'
    out.mkdir()
    log=h['evidence']/f'e530-kernel-{attempt}.log'
    base=workspace/'.zuno-active-vm/nova-builder-overlay2.qcow2'
    overlay=out/'compiler.qcow2'
    subprocess.run(['qemu-img','create','-q','-f','qcow2','-F','qcow2','-b',base,overlay],check=True)
    cmd=['qemu-system-aarch64','-machine','virt,accel=hvf','-cpu','host','-m','4096','-smp','4','-nic','none',
         '-monitor','none','-nographic','-kernel',work/'m3-builder-vmlinuz','-initrd',work/'m3-builder-initrd.img',
         '-append','root=/dev/vda1 rw console=ttyAMA0 init=/bin/bash loglevel=3',
         '-drive',f'file={overlay},format=qcow2,if=virtio']
    (out/'artifacts').mkdir()
    for name,path,ro in [('sources',scripts,True),('cfg',arch_config,True),('out',out/'artifacts',False)]:
        cmd.extend(['-virtfs',f'local,path={path},mount_tag={name},security_model=none'+(',readonly=on' if ro else '')])
    def wait(marker,timeout):
        deadline=time.monotonic()+timeout
        while time.monotonic()<deadline:
            text=log.read_bytes()
            if marker in text:
                return
            if b'BUILD_EXIT=1\r' in text or b'BUILD_EXIT=2\r' in text or guest.poll() is not None:
                break
            time.sleep(1)
        raise RuntimeError('Compiler did not reach '+str(marker)+'; see '+str(log))
    with log.open('xb') as serial:
        guest=subprocess.Popen(cmd,stdin=subprocess.PIPE,stdout=serial,stderr=serial)
        try:
            wait(b'root@',120)
            guest.stdin.write(b'stty -echo; mkdir -p /in /out /src; mount -t proc proc /proc; mount -t sysfs sysfs /sys; mount -t 9p -o ro,trans=virtio cfg /in && mount -t 9p -o ro,trans=virtio sources /src && mount -t 9p -o trans=virtio out /out && bash /src/build-thinkpad-1310-kernel.sh; echo BUILD_EXIT=$?\n')
            guest.stdin.flush()
            wait(b'BUILD_EXIT=0\r',3600)
            guest.stdin.write(b'sync; /sbin/poweroff -f\n')
            guest.stdin.flush()
            guest.wait(timeout=40)
        finally:
            if guest.poll() is None:
                guest.terminate()
                guest.wait(timeout=20)
    subprocess.run(['/usr/bin/shasum','-a','256','--quiet','-c','SHA256SUMS'],cwd=out/'artifacts',check=True)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('attempt',type=int)
    run(p.parse_args().attempt)
