"""Build the Personal storage error-message correction for guest-only testing."""
import argparse
import os
from pathlib import Path
import runpy
import shlex
import subprocess

scripts = Path(__file__).resolve().parent
support = runpy.run_path(str(scripts / 'qualify-e530-usb-rescue.py'))
builder = support['builder']
gate = runpy.run_path(str(scripts / 'check-1313-full-personal.py'))


def build(arch):
    out = gate['bulk'] / arch / 'shell-fix'
    out.mkdir(parents=True)
    artifacts = out / 'artifacts'
    artifacts.mkdir()
    log = gate['reports'] / arch / 'compiler.log'
    disk = out / 'compiler.qcow2'
    parent = builder['workspace'] / '.zuno-active-vm/nova-builder-overlay2.qcow2'
    subprocess.run(['qemu-img', 'create', '-q', '-f', 'qcow2', '-F', 'qcow2', '-b', parent, disk], check=True)
    args = ['qemu-system-aarch64', '-machine', 'virt,accel=hvf', '-cpu', 'host', '-m', '2048', '-smp', '2',
            '-kernel', builder['work'] / 'm3-builder-vmlinuz', '-initrd', builder['work'] / 'm3-builder-initrd.img',
            '-append', 'root=/dev/vda1 rw console=ttyAMA0 init=/bin/bash loglevel=3', '-nographic', '-monitor', 'none',
            '-nic', 'none', '-drive', f'file={disk},format=qcow2,if=virtio',
            '-virtfs', f'local,path={scripts.parent / "hardware-native"},mount_tag=source,security_model=none,readonly=on',
            '-virtfs', f'local,path={artifacts},mount_tag=output,security_model=none']
    def compile(guest):
        support['until'](guest, log, b'root@', 180)
        support['send'](guest, "stty -echo; echo BUILD_''READY")
        support['until'](guest, log, b'BUILD_READY', 30)
        command = f"""mount -t proc proc /proc
mount -t sysfs sysfs /sys
mountpoint -q /dev || mount -t devtmpfs dev /dev
mkdir /src-capacity /out-capacity
mount -t 9p -o ro,trans=virtio source /src-capacity
mount -t 9p -o trans=virtio output /out-capacity
sdk=/var/tmp/zuno-compiler.m4-{arch}
mkdir "$sdk/full-personal"
cp -R /src-capacity/. "$sdk/full-personal"
mount --bind /dev "$sdk/dev"
mount -t proc proc "$sdk/proc"
mountpoint -q /proc/sys/fs/binfmt_misc || mount -t binfmt_misc binfmt_misc /proc/sys/fs/binfmt_misc
if [[ ! -e /proc/sys/fs/binfmt_misc/qemu-x86_64 ]]; then cat /usr/lib/binfmt.d/qemu-x86_64.conf >/proc/sys/fs/binfmt_misc/register; fi
chroot "$sdk" sh -ec 'cd /full-personal && sh build.sh . /full-personal/bin'
cp "$sdk/full-personal/bin/zuno-settings" /out-capacity/zuno-shell
sha256sum /out-capacity/zuno-shell
sync"""
        support['send'](guest, 'bash -ec ' + shlex.quote(command) + ' && echo SHELL_BUILT || echo ASSEMBLY_FAILED_$?')
        support['until'](guest, log, b'SHELL_BUILT', 1800)
        support['send'](guest, 'sync; poweroff -f')
        if guest.wait(timeout=60):
            raise RuntimeError('Compiler shutdown')
    support['session'](args, log, compile)


if __name__ == '__main__':
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('arch', choices=('amd64','arm64'))
    build(parser.parse_args().arch)
