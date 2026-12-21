"""Assemble a disposable BIOS/USB rescue image and boot it read-only in QEMU."""
import argparse
import json
from pathlib import Path
import runpy
import shutil
import subprocess
import time

scripts = Path(__file__).resolve().parent
builder = runpy.run_path(str(scripts / 'run-thinkpad-1310-builder.py'))
h = builder['h']


def until(proc, log, marker, timeout):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        trace = log.read_bytes()
        if marker in trace:
            return trace
        if (proc.poll() is not None or b'ASSEMBLY_FAILED_' in trace or
                b'Gave up waiting for root file system' in trace):
            break
        time.sleep(0.5)
    raise RuntimeError(f'Missing {marker!r}, see {log}')


def session(args, log, action):
    with log.open('xb') as output:
        guest = subprocess.Popen(args, stdin=subprocess.PIPE, stdout=output, stderr=output)
        try:
            action(guest)
        finally:
            if guest.poll() is None:
                guest.terminate()
            guest.wait(timeout=30)


def send(guest, command):
    guest.stdin.write(command.encode() + b'\n')
    guest.stdin.flush()


def run(attempt):
    source = json.loads((h['evidence']/'amd64/run-2/verification.json').read_text())
    base = Path(source['overlay'])
    if h['digest'](base) != source['overlay_sha256']:
        raise ValueError('Source rescue digest changed')
    out = h['bulk']/f'e530-usb-{attempt}'
    report = h['evidence']/f'e530-usb-{attempt}'
    out.mkdir()
    report.mkdir()
    media = out/'engineering-rescue.qcow2'
    compiler = out/'assembly.qcow2'
    for parent, path in [(base,media),(builder['workspace']/'.zuno-active-vm/nova-builder-overlay2.qcow2',compiler)]:
        subprocess.run(['qemu-img','create','-q','-f','qcow2','-F','qcow2','-b',parent,path],check=True)
    src = out/'input'
    src.mkdir()
    for file in [scripts/'assemble-e530-rescue.sh',scripts.parent/'rescue/init.sh']:
        shutil.copyfile(file,src/file.name)
    artifacts = h['bulk']/'e530-kernel-2/artifacts'
    subprocess.run(['shasum','-a','256','--quiet','-c','SHA256SUMS'],cwd=artifacts,check=True)
    log = report/'assembly.log'
    cmd = ['qemu-system-aarch64','-machine','virt,accel=hvf','-cpu','host','-m','2048','-smp','2',
           '-nic','none','-monitor','none','-nographic','-kernel',builder['work']/'m3-builder-vmlinuz',
           '-initrd',builder['work']/'m3-builder-initrd.img','-append','root=/dev/vda1 rw console=ttyAMA0 init=/bin/bash loglevel=3']
    for disk in [compiler,media]:
        cmd.extend(['-drive',f'file={disk},format=qcow2,if=virtio'])
    for tag, folder in [('art',artifacts),('sources',src)]:
        cmd.extend(['-virtfs',f'local,path={folder},mount_tag={tag},security_model=none,readonly=on'])
    def assemble(guest):
        until(guest,log,b'root@',90)
        send(guest,'stty -echo; echo STAGE_\'\'READY')
        until(guest,log,b'STAGE_READY',20)
        send(guest,'mount -t proc proc /proc; mount -t sysfs sysfs /sys; mount -t devtmpfs dev /dev; mkdir -p /src /in; mount -t 9p -o ro,trans=virtio sources /src && mount -t 9p -o ro,trans=virtio art /in && bash /src/assemble-e530-rescue.sh || echo ASSEMBLY_FAILED_$?')
        until(guest,log,b'USB_ENGINEERING_MEDIA_BUILT',360)
        send(guest,'sync; /sbin/poweroff -f')
        guest.wait(timeout=40)
    session(cmd,log,assemble)
    serial = report/'usb-bios-boot.log'
    args = ['qemu-system-x86_64','-machine','q35','-accel','tcg','-cpu','max','-m','1024','-smp','2',
            '-display','none','-serial','stdio','-monitor','none','-nic','none','-device','qemu-xhci',
            '-drive',f'file={media},format=qcow2,readonly=on,if=none,id=usb','-device','usb-storage,drive=usb,bootindex=1']
    def probe(guest):
        until(guest,serial,b'ZUNO_RESCUE# ',150)
        send(guest,"stty -echo; echo TEST_''READY")
        until(guest,serial,b'TEST_READY',20)
        send(guest,'test "$(uname -r)" = 7.3.4-zuno-e530 && test "$(findmnt -n -o SOURCE /payload)" = /dev/sda4 && test "$(findmnt -n -o FSTYPE /payload)" = ext4 && test "$(blockdev --getro /dev/sda)" = 1 && test -s /payload/install-template.img && test -z "$(findmnt -n /work)" && echo E530_USB_READ_ONLY_CONFIRMED')
        until(guest,serial,b'E530_USB_READ_ONLY_CONFIRMED',30)
        send(guest,'poweroff -f')
        guest.wait(timeout=30)
    session(args,serial,probe)
    record = dict(architecture='amd64',boot='legacy BIOS, read-only USB mass storage only',
                  kernel_sha256=h['digest'](artifacts/'vmlinuz'),kernel_release='7.3.4-zuno-e530',
                  overlay_sha256=h['digest'](media),source_overlay_sha256=source['overlay_sha256'],
                  serial_sha256=h['digest'](serial),payload='/dev/sda4',workspace_mounted=False,
                  release_signed=False,physical_test=False)
    (report/'verified.json').write_text(json.dumps(record,indent=2)+'\n')
    print('USB rescue verified on the QEMU BIOS profile')


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('attempt',type=int)
    run(p.parse_args().attempt)
