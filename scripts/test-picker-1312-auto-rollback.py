"""Boot a signed, unconfirmed 1.3.12 slot B with its desktop service disabled on B only."""
import argparse
import configparser
import hashlib
import json
import os
from pathlib import Path
import re
import runpy
import subprocess
import tempfile

scripts = Path(__file__).resolve().parent
picker = runpy.run_path(str(scripts/'test-signed-picker-1312.py'))
cfg = picker['cfg']
support = runpy.run_path(str(scripts/'test-fresh-retention-ab.py'))['support']
hash_root = runpy.run_path(str(scripts/'audit-desktop-update-trial.py'))['hash_root']
bulk, reports = cfg['bulk']/'automatic-rollback', cfg['report']/'automatic-rollback'


def arm(arch):
    disks, logs = bulk/arch, reports/arch
    disks.mkdir(parents=True)
    logs.mkdir(parents=True)
    signed = cfg['bulk']/'signed-tests'/arch
    source = signed/'install.qcow2'
    child = disks/'trial.qcow2'
    (disks/'picker-folder').symlink_to(signed/'picker-folder')
    rescue = Path('/Volumes/Seagate/ZunoOS-managed-alpha-1.3.11-qemu-r1/media')/arch/'managed-alpha-rescue.img'
    arm_trial(arch,source,child,logs,rescue)


def arm_trial(arch,source,child,logs,rescue, *, slot='B'):
    other, partition = {'A': ('B', '4'), 'B': ('A', '5')}[slot]
    if source.stat().st_mode & 0o222:
        raise ValueError('Staged parent must be frozen')
    if child.exists() or child.is_symlink():
        raise FileExistsError(child)
    subprocess.run(['qemu-img','create','-q','-f','qcow2','-F','qcow2','-b',source,child],check=True)
    with tempfile.TemporaryDirectory(dir=child.parent) as tmp:
        guest = support['Guest'](arch,rescue,logs/'fixture.log',Path(tmp),support['disk_args'](child,'qcow2','test-child'),
                                 readonly=True,image_format='raw',prioritize_os_disk=True)
        try:
            support['prompt'](guest)
            support['check'](guest, rf'''test "$(cat /sys/block/vdb/serial)" = test-child
part=$(blkid -t LABEL=ZUNOBOOT -o device /dev/vdb*)
test -b "$part"
mkdir /run/trialboot
mount "$part" /run/trialboot
cd /run/trialboot/grub
grub-editenv grubenv list >/run/before
cat /run/before
grep -Fx 'ORDER={slot} {other}' /run/before
grep -Fx '{slot}_TRY=0' /run/before
grep -Fx '{slot}_OK=1' /run/before
test "$(grep -c 'set rootpart={partition}$' grub.cfg)" = 1
test "$(grep -c ' ro rootfstype=' grub.cfg)" = 1
test "$(grep -c test_fault grub.cfg)" = 0
sed -i 's/set rootpart={partition}$/set rootpart={partition}\n  set test_fault=systemd.mask=zuno-session.service/;s/ ro rootfstype=/ $test_fault ro rootfstype=/' grub.cfg
test "$(grep -c systemd.mask=zuno-session.service grub.cfg)" = 1
grub-editenv grubenv list | cmp - /run/before
cd /
sync
umount /run/trialboot
echo SIGNED_{slot}_TRIAL_SESSION_FAULT_ARMED'''.replace('\n','; '))
            guest.shutdown('poweroff -f')
        finally:
            guest.close()
    child.chmod(0o400)


def audit_boot_logs(logs, trial_version="1.3.12"):
    for label, seq in [('fallback',['B','A']),('cold-boot',['A'])]:
        log = (logs/label/'boot.log').read_text()
        if re.findall(r'GRUB_SELECT slot=([AB])',log) != seq:
            raise ValueError('Unexpected boot order')
        fail = f'HEALTH_FAILED slot=B version={trial_version} reboot_for_bootloader_fallback=1'
        if log.count(fail)!=len(seq)-1 or log.count('reboot: Restarting system')!=len(seq)-1:
            raise ValueError('Unexpected failure or reboot count')
        required = ([fail,'reboot: Restarting system'] if label=='fallback' else []) + [
            'GRUB_SELECT slot=A','HEALTHY slot=A version=1.3.10','LOGIN_ACTIVE','ZUNO_UPDATE_UI FILES count=2',
            'ZUNO_UPDATE_UI FILES count=2','INSTALL_WORKER_BEGIN active=A bundle=bad.raucb',
            'TRUST_REFUSED inactive_slot_untouched=1','ZUNO_UPDATE_UI REFUSED','reboot: Power down']
        pos=0
        for marker in required:
            pos=log.index(marker,pos)+len(marker)
        if ('CONFIRM_MARKED slot=B' in log or 'HEALTHY slot=B' in log or 'CONFIRM_MARKED slot=A' not in log
                or log.count('INSTALL_WORKER_BEGIN')!=1):
            raise ValueError('Trial confirmation or worker mismatch')


def audit(arch):
    from_previous = cfg['report']/'signed-tests'/arch/'slot-readback.json'
    baseline = json.loads(from_previous.read_bytes())
    manifest = cfg['report']/arch/'update-manifest.raucm'
    proof = json.loads((cfg['report']/'signed-bundle-verification.json').read_text())['architectures'][arch]
    if hashlib.sha256(manifest.read_bytes()).hexdigest() != proof['manifest_sha256']:
        raise ValueError('Unexpected signed manifest')
    spec = configparser.ConfigParser()
    spec.read(manifest)
    logs, disks = reports/arch, bulk/arch
    audit_boot_logs(logs)
    checks={}
    for slot,size,key in [('A',(cfg['trial']['bulk']/arch/'r2/root/trial.squashfs').stat().st_size,'restored-A'),
                          ('B',spec.getint('image.rootfs','size'),'install-B')]:
        record=hash_root(disks/'cold-boot.qcow2',disks,size,slot)
        if record!=baseline[key] or (slot=='B' and record['prefix_sha256']!=spec['image.rootfs']['sha256']):
            raise ValueError('Root slot bytes changed: '+slot)
        checks[slot]=record
    (logs/'slot-readback.json').write_text(json.dumps(checks,indent=2)+'\n')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('arch',choices=('amd64','arm64'))
    p.add_argument('phase',choices=('arm','fallback','cold-boot','retry','audit'))
    args=p.parse_args()
    os.umask(0o077)
    if args.phase=='arm': arm(args.arch)
    elif args.phase=='audit': audit(args.arch)
    elif args.phase=='retry':
        picker['run'](args.arch,'retry',location=(bulk,reports))
    else:
        first=args.phase=='fallback'
        picker['run'](args.arch,'restored',location=(bulk,reports),parent_name='trial' if first else 'fallback',
                      label=args.phase,failed_trial='1.3.12' if first else None)
