"""Retry the release bundle from the recovered A desktop after removing the test-only fault."""
import argparse
import json
import os
from pathlib import Path
import re
import runpy
import subprocess
import tempfile

scripts = Path(__file__).resolve().parent
rollback = runpy.run_path(str(scripts/'rollback-clean-package-1312-r2.py'))
release = rollback['release']
package = rollback['package']
evidence = release['evidence']/'clean-picker-retry'
bulk = package.parent/'ZunoOS-1312-r2-picker-retry'
require, sha = release['require'], release['sha']


def clear_fault(arch, directory, logs, recovered, original, *, media_package=package):
    image = directory/'recovered.qcow2'
    require(not image.exists() and not image.is_symlink(), 'Expected new disposable overlay')
    for source in (recovered, original):
        require(source.is_file() and not source.stat().st_mode & 0o222, 'Expected a frozen source')
    subprocess.run(['qemu-img','create','-q','-f','qcow2','-F','qcow2','-b',recovered,image],check=True)
    vm = rollback['trial']['support']
    devices = vm['disk_args'](image,'qcow2','retry-child') + vm['disk_args'](original,'qcow2','original-grub',True)
    rescue = media_package/'media'/arch/'managed-alpha-rescue.img'
    # Reconstruct the previous fault from the unmodified config and insist on an exact
    # match before restoring it. Keep the recovered disk's grubenv (including counters).
    command = r'''test "$(cat /sys/block/vdb/serial)" = retry-child
test "$(cat /sys/block/vdc/serial)" = original-grub
test "$(blockdev --getro /dev/vdc)" = 1
target=$(blkid -t LABEL=ZUNOBOOT -o device /dev/vdb*)
source=$(blkid -t LABEL=ZUNOBOOT -o device /dev/vdc*)
test -b "$source" && test -b "$target"
mkdir /run/reference /run/retry
mount -o ro "$source" /run/reference
mount "$target" /run/retry
cd /run/retry/grub
cp grubenv /run/grubenv.before
grub-editenv grubenv list
test "$(grep -c test_fault /run/reference/grub/grub.cfg)" = 0
sed 's/set rootpart=5$/set rootpart=5\n  set test_fault=systemd.mask=zuno-session.service/;s/ ro rootfstype=/ $test_fault ro rootfstype=/' /run/reference/grub/grub.cfg >/run/with-fault
grep -Fq 'set test_fault=systemd.mask=zuno-session.service' /run/with-fault
cmp /run/with-fault grub.cfg
cp /run/reference/grub/grub.cfg grub.cfg
sync
cmp /run/reference/grub/grub.cfg grub.cfg
cmp /run/grubenv.before grubenv
cd /
umount /run/retry
umount /run/reference
echo GRUB_CONFIG_RESTORED_RECOVERED_ENV_PRESERVED'''
    with tempfile.TemporaryDirectory(dir=directory) as tmp:
        guest = vm['Guest'](arch,rescue,logs/'clear-fault.log',Path(tmp),devices,readonly=True,prioritize_os_disk=True)
        try:
            vm['prompt'](guest)
            vm['check'](guest,command.replace('\n','; '))
            guest.shutdown('poweroff -f')
        finally:
            guest.close()
    image.chmod(0o400)


def exercise(arch):
    previous = json.loads((rollback['evidence']/arch/'result.json').read_bytes())
    verified = json.loads((evidence/'package-verification.json').read_bytes())
    require(previous['next_cold_boot']=='1.3.10 A' and previous['index_sha256']==verified['index_sha256']
            and sha(package/'release-index.json')==verified['index_sha256'],'Wrong recovered state or release')
    recovered = rollback['bulk']/arch/'cold-boot.qcow2'
    original = rollback['clean']['disks']/arch/'first-update.qcow2'
    # Check that the reference config and the recovered disk belong to the same trial.
    chain = json.loads(subprocess.check_output(['qemu-img','info','--backing-chain','--output=json',recovered]))
    expected = [recovered,recovered.with_name('fallback.qcow2'),recovered.with_name('trial.qcow2'),original,original.with_name('installed.qcow2')]
    require([Path(row['filename']).resolve() for row in chain]==[p.resolve() for p in expected], 'Unexpected recovery lineage')
    directory, logs = bulk/arch, evidence/arch
    directory.mkdir(parents=True)
    logs.mkdir()
    clear_fault(arch,directory,logs,recovered,original)
    rollback['clean']['picker']['desktop'](arch,'recovered','retry',location=(bulk,evidence),media_package=package)
    audit(arch)


def audit(arch):
    directory, logs = bulk/arch, evidence/arch
    inventory = json.loads((package/'inventory/source-inventory.json').read_bytes())['architectures'][arch]
    before = (logs/'retry/boot.log').read_text()
    after = (logs/'retry-B/boot.log').read_text()
    for trace,slot in ((before,'A'),(after,'B')):
        require(re.findall(r'GRUB_SELECT slot=([AB])',trace)==[slot] and 'HEALTH_FAILED' not in trace,
                'Unexpected boot selection or unhealthy session')
    markers = ['HEALTHY slot=A version=1.3.10','LOGIN_ACTIVE','ZUNO_UPDATE_UI FILES count=1',
               'ZUNO_UPDATE_UI SUBMITTED','INSTALL_WORKER_BEGIN active=A bundle=managed-alpha-update.raucb',
               'ZUNO_TRUST VERIFIED manifest_sha256='+inventory['manifest_sha256']+' payload_verity=1',
               'INSTALL_WORKER_COMPLETE verified_exit=0','ZUNO_UPDATE_UI READY','reboot: Power down']
    pos = 0
    for marker in markers:
        pos = before.index(marker,pos)+len(marker)
    require(before.count('INSTALL_WORKER_BEGIN')==1, 'Expected one update')
    for marker in ('CONFIRM_MARKED slot=B','HEALTHY slot=B version=1.3.12','LOGIN_ACTIVE','reboot: Power down'):
        require(marker in after,marker)
    require('1.3.12 | slot B' in (logs/'retry-B/system.txt').read_text(),'Visible slot B')
    root = rollback['trial']['hash_root'](directory/'retry-B.qcow2',directory,0,'B')
    require(root['bytes']==2**30 and root['partition_sha256']==inventory['root_readback']['partition_sha256'], 'B readback')
    result = dict(architecture=arch,recovered='1.3.10 A',after_picker_retry='1.3.12 B',
                  healthy=True,boot_confirmed=True,graphical_login=True,manifest_sha256=inventory['manifest_sha256'],
                  slot_B_sha256=root['partition_sha256'])
    (logs/'result.json').write_text(json.dumps(result,indent=2)+'\n')
    print(arch,'recovered A picker retry and confirmed B boot passed',flush=True)


def summarize():
    for arch in release['arches']:
        require(json.loads((evidence/arch/'result.json').read_bytes())['boot_confirmed'], arch)
    report = """ZunoOS Managed Alpha 1.3.12 revision 2 • Retry after automatic rollback

x86-64 BIOS QEMU   PASS   Recovered 1.3.10 A → desktop picker → confirmed 1.3.12 B
ARM64 UEFI QEMU    PASS   Recovered 1.3.10 A → desktop picker → confirmed 1.3.12 B

Both runs started on disposable copies of the recovered A disk from the clean-install rollback rehearsal. The test restored the original GRUB configuration to remove the B-only session mask. It verified that the recovered boot selection and counters were byte-for-byte unchanged by that setup step.

After graphical login on A, the tester reviewed and confirmed the packaged update in the desktop picker. Each guest verified the signed manifest and verity payload, completed one installation and displayed “Update verified”. After shutdown and a cold boot, the bootloader selected B directly. B passed its health check, marked the boot successful and accepted graphical login. System details displayed 1.3.12 | slot B. The complete 1 GiB B partition matched the reference in the signed inventory.

Logs, screenshots and digests are in the architecture folders on Macintosh HD2. Disposable disks are on Seagate. Physical ARM64 testing remains pending.
"""
    (evidence/'Verified-results.txt').write_text(report)
    sums = evidence/'Evidence-SHA256SUMS'
    files = sorted(p for p in evidence.rglob('*') if p.is_file() and p!=sums)
    sums.write_text(''.join(f'{sha(p)}  {p.relative_to(evidence)}\n' for p in files))
    subprocess.run(['shasum','-a','256','--quiet','-c',sums.name],cwd=evidence,check=True)
    print(f'{len(files)} evidence files verified')


if __name__=='__main__':
    os.umask(0o077)
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('phase',choices=(*release['arches'],'summarize'))
    args=parser.parse_args()
    if args.phase=='summarize': summarize()
    else: exercise(args.phase)
