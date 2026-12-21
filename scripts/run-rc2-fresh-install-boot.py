#!/usr/bin/env python3
"""Boot the exact regular-file installation created by independent signed rescue."""
import argparse
import json
import os
from pathlib import Path
import runpy
import secrets
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
GATE = runpy.run_path(str(ROOT/'scripts/run-rc2-install-recovery.py'))
TRUST, SIGNED, VERSION = (GATE[k] for k in ('TRUST', 'SIGNED', 'VERSION'))
require, sha = TRUST['require'], TRUST['sha']


def run(arch, work, evidence):
    require(work.resolve().is_relative_to(TRUST['RELEASES']) and work.stat().st_mode & 0o077 == 0,
            'Use private HD2 scratch')
    record = TRUST['AUTH']['signed_r2_evidence']()['architectures'][arch]
    rescue = TRUST['PACKAGE']/'media'/arch/'managed-alpha-rescue.img'
    release = VERSION['R2']/arch
    require(sha(rescue) == record['rescue']['signed_rescue_sha256'] and
            sha(release/'managed-alpha.squashfs') == record['updates']['root_sha256'] and
            sha(release/'rescue-template-pin.txt') == record['rescue']['signed_pin_sha256'],
            'Signed media or template inputs mismatch')
    keys = {role: secrets.token_hex(16) for role in ('disk','recovery','login')}
    evidence.mkdir(mode=0o700, parents=True)
    with tempfile.TemporaryDirectory(prefix=arch+'-fresh-', dir=work) as temp:
        scratch = Path(temp)
        workspace = scratch/'workspace.qcow2'
        SIGNED['overlay'](SIGNED['BUILD']/arch/'signed-rescue-work.img', workspace)
        output = scratch/'installed.qcow2'
        size = (VERSION['RC1']/arch/'fresh-installed.img').stat().st_size
        subprocess.run(['qemu-img','create','-q','-f','qcow2',str(output),str(size)],check=True)
        log = evidence/'rescue.serial.log'
        disks = ('-drive',f'file={workspace},format=qcow2,if=virtio,discard=unmap',
                 '-drive',f'file={output},format=qcow2,if=virtio,detect-zeroes=unmap,discard=unmap')
        guest = TRUST['Guest'](arch,rescue,log,scratch,disks,readonly=True)
        print(arch, 'independent rescue provisioning', flush=True)
        try:
            guest.wait('ZUNO_RESCUE# ',timeout=420)
            guest.send("stty -echo; printf '\\nRC2_RESCUE_READY\\n'")
            guest.wait('\nRC2_RESCUE_READY')
            SIGNED['HELPERS']['provision_from_signed_rescue'](guest,arch,release,keys,expected_version='1.3.1')
            command = (f'test "$(stat -c %s /work/managed-alpha.img)" = {size} && '
                       f'test "$(blockdev --getsize64 /dev/vdc)" = {size} && '
                       'test "$(blockdev --getro /dev/vda)" = 1 && '
                       'cat /work/managed-alpha.img > /dev/vdc && sync && '
                       'test "$(sha256sum /work/managed-alpha.img | cut -d\' \' -f1)" = '
                       '"$(sha256sum /dev/vdc | cut -d\' \' -f1)"')
            GATE['check'](guest,'FRESH_EXPORT', command,timeout=1500)
            guest.shutdown('sync; umount /work && poweroff -f')
        finally:
            guest.close()
            SIGNED['credentials_absent'](log,keys)
        ordinary = evidence/'ordinary-A.serial.log'
        extras = ('-device','virtio-gpu-pci,xres=1024,yres=768','-device','qemu-xhci',
                  '-device','usb-kbd','-device','usb-tablet')
        if arch == 'arm64':
            dtb = scratch/'wake.dtb'
            runpy.run_path(str(ROOT/'scripts/prepare-arm64-uefi-rtc-dtb.py'))['prepare_dtb'](dtb)
            extras += ('-dtb',str(dtb))
        guest = TRUST['Guest'](arch,output,ordinary,scratch,extras,image_format='qcow2',arm_device_tree=arch=='arm64')
        print(arch, 'ordinary newly installed A boot', flush=True)
        try:
            guest.wait('ZUNO_M9 GRUB_SELECT slot=A')
            guest.wait('ZUNO_M9 HEALTHY slot=A version=1.3.1',keys['recovery'])
            require(guest.unlock_count == 1 and b'debug-shell.service' not in ordinary.read_bytes(),
                    'Unexpected ordinary boot or recovery unlock')
        finally:
            guest.close()
            SIGNED['credentials_absent'](ordinary,keys)
        (evidence/'verified.json').write_text(json.dumps({'architecture':arch,'result':'verified',
            'rescue_sha256':sha(rescue),'export_compared_bytes':size,'cold_boot_slot':'A',
            'version':'1.3.1','unlock':'new recovery key','root_sha256':record['updates']['root_sha256'],
            'logs':{p.name:sha(p) for p in (log,ordinary)}},indent=2)+'\n')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('arch',choices=('amd64','arm64'))
    parser.add_argument('work',type=Path)
    parser.add_argument('evidence',type=Path)
    args=parser.parse_args()
    os.umask(0o077)
    run(args.arch,args.work,args.evidence)
