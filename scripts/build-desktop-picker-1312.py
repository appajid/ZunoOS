"""Prepare a 1.3.12 RAUC bundle and an isolated pre-signing desktop boot."""
import argparse
import os
import shlex
from pathlib import Path
import runpy
import shutil
import subprocess

scripts = Path(__file__).resolve().parent
trial = runpy.run_path(str(scripts/'build-desktop-update-trial.py'))
support = trial['support']
bulk = Path('/Volumes/Seagate/ZunoOS-desktop-update-1312-r1/revision-2')
report = (scripts.parent/'build/desktop-update-1312-r1/revision-2').resolve()


def build(arch):
    os.umask(0o077)
    base = bulk/arch
    base.mkdir(parents=True)
    logs = report/arch
    logs.mkdir(parents=True)
    input_dir = base/'input'
    input_dir.mkdir()
    shutil.copyfile(scripts/'build-notepad-ab.sh',input_dir/'build.sh')
    shutil.copytree(scripts.parent/'updates-c1-r1', input_dir/'updater', ignore=shutil.ignore_patterns('target'))
    builder = support['builder']
    shell_disk = builder['workspace']/'.zuno-active-vm/nova-builder-overlay2.qcow2'
    picker = trial['bulk']/arch/'r2'
    for name, parent in [('compiler',shell_disk),('preview',picker/'trial.qcow2')]:
        subprocess.run(['qemu-img','create','-q','-f','qcow2','-F','qcow2','-b',parent,base/(name+'.qcow2')],check=True)
    args = ['qemu-system-aarch64','-machine','virt,accel=hvf','-cpu','host','-smp','4','-m','4096',
            '-nic','none','-monitor','none','-nographic','-kernel',builder['work']/'m3-builder-vmlinuz',
            '-initrd',builder['work']/'m3-builder-initrd.img','-append','root=/dev/vda1 rw console=ttyAMA0 init=/bin/bash loglevel=3',
            '-drive',f'file={base}/compiler.qcow2,format=qcow2,if=none,id=compiler','-device','virtio-blk-pci,drive=compiler,bootindex=1',
            '-drive',f'file={base}/preview.qcow2,format=qcow2,if=none,id=preview','-device','virtio-blk-pci,drive=preview,serial=picker-preview']
    artifacts = base/'artifacts'
    artifacts.mkdir()
    for tag, source in [('input',input_dir),('picker',picker/'root'),
                        ('signed',Path('/Volumes/Seagate/ZunoOS-fresh-retention-ab-r1')/arch),('alpha',artifacts)]:
        flags = '' if tag=='alpha' else ',readonly=on'
        args.extend(['-virtfs',f'local,path={source},mount_tag={tag},security_model=none{flags}'])
    log = logs/'build.log'
    def compile(guest):
        support['until'](guest,log,b'root@',180)
        support['send'](guest,"stty -echo; echo COMPILER_''READY")
        support['until'](guest,log,b'COMPILER_READY',20)
        command = f"""mount -t proc proc /proc
mount -t sysfs sysfs /sys
mountpoint -q /dev || mount -t devtmpfs dev /dev
mkdir -p /input /picker /signed /alpha
for tag in input picker signed; do mount -t 9p -o trans=virtio,ro "$tag" "/$tag"; done
mount -t 9p -o trans=virtio alpha /alpha
modprobe loop
bash /input/build.sh {arch} desktop-update
test "$(cat /sys/block/vdb/serial)" = picker-preview
test "$(blkid -s PARTLABEL -o value /dev/vdb4)" = ZUNO_ROOT_A
root=/alpha/{arch}/root.squashfs
size=$(stat -c %s "$root")
test "$size" -lt "$(blockdev --getsize64 /dev/vdb4)"
dd if="$root" of=/dev/vdb4 bs=4M conv=fsync,notrunc status=none
cmp -n "$size" "$root" /dev/vdb4
sync"""
        support['send'](guest, 'bash -ec '+shlex.quote(command)+' && echo CANDIDATE_READY || echo ASSEMBLY_FAILED_$?')
        support['until'](guest,log,b'CANDIDATE_READY',2000)
        support['send'](guest,'sync; poweroff -f')
        if guest.wait(timeout=60): raise RuntimeError('Builder shutdown failed')
    support['session'](args,log,compile)
    (base/'preview.qcow2').chmod(0o400)
    for name in ('construction.raucb','root.squashfs','update-manifest.raucm'):
        path=artifacts/arch/name
        path.chmod(0o400)
        if name=='update-manifest.raucm': shutil.copyfile(path,logs/name)
        else: (logs/name).symlink_to(path)

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('arch',choices=('amd64','arm64'))
    build(p.parse_args().arch)
