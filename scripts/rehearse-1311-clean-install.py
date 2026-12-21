"""Rehearse the signed rescue guide on exclusively new file-backed QEMU disks."""
import argparse
import json
import os
from pathlib import Path
import runpy
import subprocess
import tempfile

SCRIPTS = Path(__file__).resolve().parent
support = runpy.run_path(str(SCRIPTS / 'storage-profile-rescue.py'))
check = support['check']
PACKAGE = Path('/Volumes/Seagate/ZunoOS-managed-alpha-1.3.11-qemu-r1')
BULK = Path('/Volumes/Seagate/ZunoOS-1311-tester-rehearsal-r1')
REPORT = (SCRIPTS.parent / 'build/1311-tester-rehearsal-r1').resolve()


def new_disk(path, size):
    if path.exists():
        raise FileExistsError(path)
    subprocess.run(['qemu-img', 'create', '-q', '-f', 'qcow2', path, size], check=True)


def install(arch, *, bulk=BULK, report=REPORT, package=PACKAGE, trial=None):
    os.umask(0o077)
    disks, out = bulk / arch, report / arch
    disks.mkdir()
    out.mkdir()
    keys = json.loads((SCRIPTS.parent / 'config/c2-credentials.local.json').read_text())[arch]
    rescue = package / 'media' / arch / 'managed-alpha-rescue.img'
    work, export = disks / 'workspace.qcow2', disks / 'installed.qcow2'
    new_disk(work, '16G')
    new_disk(export, '8900M')
    devices = support['disk_args'](work, 'qcow2', 'tester-work')
    for phase in ('prepare', 'install'):
        if phase == 'install':
            devices += support['disk_args'](export, 'qcow2', 'tester-export')
            if trial is not None:
                devices += support['disk_args'](trial[0], 'raw', 'uuid-tools', readonly=True)
        log = out / (phase + '.log')
        with tempfile.TemporaryDirectory() as name:
            g = support['Guest'](arch, rescue, log, Path(name), devices, readonly=True, prioritize_os_disk=True)
            try:
                support['prompt'](g)
                check(g, 'test "$(cat /sys/block/vdb/serial)" = tester-work; '
                         'test "$(blockdev --getsize64 /dev/vdb)" = 17179869184; '
                         'test "$(blockdev --getro /dev/vda)" = 1')
                if phase == 'prepare':
                    check(g, 'test -z "$(blkid /dev/vdb)"; mkfs.ext4 -q -m 0 -L ZUNOWORK /dev/vdb; sync')
                else:
                    check(g, 'test "$(findmnt -n -o SOURCE /work)" = /dev/vdb; '
                             'test "$(findmnt -n -o FSTYPE /work)" = ext4; '
                             'test "$(findmnt -n -o OPTIONS /payload | cut -d, -f1)" = ro; '
                             f'test "$(cat /etc/zunoos/rescue-arch)" = {arch}; cat /etc/zunoos/install-source.pin')
                    if trial is not None:
                        trial[1](g, check)
                    g.send('read arch pin </etc/zunoos/install-source.pin; '
                           'zuno-provision /payload/install-template.img /work/installed.img "$arch" "$pin" '
                           '--create-new-image --desktop-storage; echo PROVISION_RC=$?')
                    if b'ZUNO_TRUST RESCUE_PIN_VERIFIED' not in g.wait('Disk unlock: '):
                        raise ValueError('Missing authenticated template')
                    g.send(keys['disk'])
                    for prompt, role in [('Confirm disk unlock', 'disk'), ('Recovery', 'recovery'),
                                         ('Confirm recovery', 'recovery'), ('Desktop password', 'login'),
                                         ('Confirm desktop password', 'login')]:
                        g.wait(prompt + ': ')
                        g.send(keys[role])
                    result = g.wait('PROVISION_RC=', timeout=1800)
                    if g.wait('\n').strip() != b'0' or f'M12_INSTALL_COMPLETE arch={arch}'.encode() not in result:
                        raise RuntimeError('Provision failed')
                    check(g, 'cd /work; test "$(stat -c %a installed.img)" = 600; '
                             'test "$(stat -c %a installed.luks-header)" = 600; test ! -e installed.img.partial; '
                             'zuno-rescue bind /work/installed.img /work/installed.luks-header /work/installed.binding; '
                             'grep -Fx state_bytes=6979321856 installed.binding; sha256sum installed.binding', 600)
                    check(g, 'cd /work; test "$(cat /sys/block/vdc/serial)" = tester-export; '
                             'test "$(blockdev --getsize64 /dev/vdc)" = "$(stat -c %s installed.img)"; '
                             'test "$(stat -c %s installed.img)" = 9332326400; '
                             'dd if=installed.img of=/dev/vdc bs=4M conv=sparse,notrunc,fsync status=none; '
                             'cmp -n 9332326400 installed.img /dev/vdc; echo FULL_EXPORT_MATCH; cd /; sync; umount /work', 1800)
                g.shutdown('sync; poweroff -f')
            finally:
                g.close()
                if any(value.encode() in log.read_bytes() for value in keys.values()):
                    raise RuntimeError('Credential in serial log')
    work.chmod(0o400)
    export.chmod(0o400)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('arch', choices=['amd64', 'arm64'])
    install(parser.parse_args().arch)
