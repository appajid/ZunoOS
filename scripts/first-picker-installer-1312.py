"""Build the picker-enabled 1.3.10 installer template and qualify its first desktop update."""
import argparse
import json
import os
from pathlib import Path
import re
import runpy
import subprocess
import tempfile
import time

scripts = Path(__file__).resolve().parent
release = runpy.run_path(str(scripts / 'package-managed-alpha-1312.py'))
clean = runpy.run_path(str(scripts / 'rehearse-clean-1312.py'))
vm = release['support']
package = release['package']
bulk = Path('/Volumes/Seagate/ZunoOS-first-picker-1312-r1')
report = release['build'] / 'first-picker-1312-r1'
roots = Path('/Volumes/Seagate/ZunoOS-desktop-update-r1')
sha, require = release['sha'], release['require']
bundle = 'managed-alpha-update.raucb'


def verify_package():
    require(sha(package/'release-index.json') == 'f1ed89c11975dae36dced7fd7d365a40b297342bc915ffeb6a4daee07d86e6a7', 'Wrong parent release')
    result = release['verify']['verify'](package, release['trust'], release['enrollment'], release['openssl'])
    report.mkdir(exist_ok=True)
    (report/'parent-verification.json').write_text(json.dumps(result, indent=2)+'\n')


def prepare(arch):
    require(json.loads((report/'parent-verification.json').read_bytes())['verified_artifacts']==9, 'Parent package')
    out, disks = report/arch, bulk/arch
    out.mkdir()
    disks.mkdir(parents=True)
    base = package/'media'/arch/'managed-alpha-rescue.img'
    root = roots/arch/'r2/root/trial.squashfs'
    build_log = release['build']/'desktop-update-r1'/arch/'r2/build.log'
    digest = sha(root)
    baseline = release['read'](release['build']/'desktop-update-r1/Verified-results.json')['architectures'][arch]
    require(digest == baseline['engineering_slot_A_sha256'], 'Unqualified picker root')
    require(f'{digest}  /out/trial.squashfs' in build_log.read_text(), 'Unrecognized picker build')
    image = disks/'installer.qcow2'
    subprocess.run(['qemu-img','create','-q','-f','qcow2','-F','raw','-b',base,image],check=True)
    with tempfile.TemporaryDirectory() as tmp:
        guest = vm['Guest'](arch,image,out/'prepare.log',Path(tmp),vm['disk_args'](root,'raw','picker-source',True),
                            image_format='qcow2',prioritize_os_disk=True)
        try:
            vm['prompt'](guest)
            check = lambda cmd: vm['check'](guest,cmd,1200)
            check('test "$(cat /sys/block/vdb/serial)" = picker-source; test "$(blockdev --getro /dev/vdb)" = 1; '
                  'test "$(findmnt -no SOURCE /payload)" = /dev/vda4; test "$(findmnt -no SOURCE /)" = /dev/vda3; '
                  'zuno-rescue-verify verify-rescue-pin; read arch old </etc/zunoos/install-source.pin; '
                  f'test "$arch" = {arch}; echo "$old  /payload/install-template.img" | sha256sum -c; '
                  'mkdir /run/picker-source; mount -o ro /dev/vdb /run/picker-source; '
                  'test "$(cat /run/picker-source/usr/lib/zunoos/system-version)" = 1.3.10; '
                  'test -s /run/picker-source/etc/systemd/system/state-inbox.mount; '
                  'test -s /run/picker-source/etc/systemd/system/zuno-desktop-update@.service; umount /run/picker-source')
            check('blockdev --setrw /dev/vda4; mount -o remount,rw /payload; '
                  'L=$(losetup --find --show --partscan /payload/install-template.img); udevadm settle; '
                  'd="${L}p4"; test "$(blkid -s PARTLABEL -o value "$d")" = ZUNO_ROOT_A; '
                  'test "$(blockdev --getsize64 "$d")" = 1073741824; '
                  'mount -o ro "$d" /run/picker-source; test "$(cat /run/picker-source/usr/lib/zunoos/system-version)" = 1.3.10; '
                  'test ! -e /run/picker-source/etc/systemd/system/zuno-desktop-update@.service; umount /run/picker-source; '
                  'dd if=/dev/vdb of="$d" bs=4M conv=notrunc,fsync status=none; '
                  f'echo "$(head -c {root.stat().st_size} "$d" | sha256sum)" | grep -F {digest}; '
                  'losetup -d "$L"; sync; mount -o remount,ro /payload; sha256sum /payload/install-template.img')
            matches = re.findall(rb'([0-9a-f]{64})  /payload/install-template.img',guest.log.read_bytes())
            require(len(matches)==1,'Expected revised template digest')
            pin = matches[0].decode()
            check('blockdev --setrw /dev/vda3; mount -o remount,rw /; '
                  f'echo "{arch} {pin}" >/etc/zunoos/install-source.pin; '
                  'sync; mount -o remount,ro /; '
                  'if zuno-rescue-verify verify-rescue-pin; then exit 1; fi; echo OLD_SIGNATURE_REFUSED')
            guest.shutdown('poweroff -f')
        finally:
            guest.close()
    image.chmod(0o400)
    (out/'rescue-template-pin.txt').write_text(f'ZUNO_RESCUE_PIN_V1\n{arch} {pin}\n')
    (out/'template.json').write_text(json.dumps(dict(template_sha256=pin,picker_root_sha256=digest,
            installer_overlay_sha256=sha(image)),indent=2)+'\n')


def preflight_disk(arch):
    # Use a child of a genuinely blank-disk install for the pre-signing UI check.
    # Full provisioning from the revised template requires its detached production CMS.
    out, disks = report/arch, bulk/arch
    root = roots/arch/'r2/root/trial.squashfs'
    proof = json.loads((out/'template.json').read_bytes())
    require(sha(root)==proof['picker_root_sha256'],'Wrong template root')
    parent = clean['bulk']/arch/'installed.qcow2'
    original_log = clean['report']/arch/'install.log'
    require(b'FULL_EXPORT_MATCH' in original_log.read_bytes() and not parent.stat().st_mode & 0o222,'Clean-install source')
    disk = disks/'qa-baseline.qcow2'
    require(not disk.exists(), 'Existing preflight')
    subprocess.run(['qemu-img','create','-q','-f','qcow2','-F','qcow2','-b',parent,disk],check=True)
    with tempfile.TemporaryDirectory() as tmp:
        g = vm['Guest'](arch,package/'media'/arch/'managed-alpha-rescue.img',out/'preflight-disk.log',Path(tmp),
                        vm['disk_args'](disk,'qcow2','qa-install')+vm['disk_args'](root,'raw','qa-root',True),
                        readonly=True,prioritize_os_disk=True)
        try:
            vm['prompt'](g)
            vm['check'](g,'test "$(cat /sys/block/vdb/serial)" = qa-install; test "$(cat /sys/block/vdc/serial)" = qa-root; '
                        'test "$(blkid -s PARTLABEL -o value /dev/vdb4)" = ZUNO_ROOT_A; '
                        'dd if=/dev/vdc of=/dev/vdb4 bs=4M conv=notrunc,fsync status=none; '
                        f'cmp -n {root.stat().st_size} /dev/vdc /dev/vdb4; echo BASELINE_ROOT_MATCH',600)
            g.shutdown('poweroff -f')
        finally:
            g.close()
    disk.chmod(0o400)


def desktop(arch,parent,label,*,location=(bulk,report),media_package=package,update_manifest=None,updated_version="1.3.12"):
    exercise = clean['previous']['qa']['qa']['desktop']['exercise']
    if update_manifest is None:
        update_manifest = release['read'](release['updates']/'signed-bundle-verification.json')['architectures'][arch]['manifest_sha256']
    def update(ui):
        ui.event('SYSTEM_SNAPSHOT valid=1',lambda:ui.q.key('f12'))
        require('version=1.3.10 slot=A' in ui.guest.wait('\n').decode() and '1.3.10' in ui.snap('system'),'Baseline desktop')
        ui.event('ZUNO_UPDATE_UI FILES count=1',lambda:ui.q.key('u'))
        ui.snap('picker')
        ui.q.key('ret')
        time.sleep(.5)
        review = ui.snap('review').lower()
        require(bundle in review and 'install signed update' in review,'Bundle confirmation')
        ui.event('ZUNO_UPDATE_UI SUBMITTED',lambda:ui.q.key('ret'))
        ui.guest.wait('ZUNO_TRUST VERIFIED manifest_sha256='+update_manifest+' payload_verity=1',timeout=600)
        ui.guest.wait('INSTALL_WORKER_COMPLETE verified_exit=0',timeout=600)
        for _ in range(60):
            ui.event('ZUNO_DESKTOP CONTROL_REPLY',lambda:ui.q.key('r'))
            if b'ZUNO_UPDATE_UI READY' in ui.guest.log.read_bytes(): break
            time.sleep(1)
        else: raise RuntimeError('Desktop did not report update ready')
        require('update verified' in ui.snap('ready').lower(), 'Missing visible update confirmation')
        ui.event('SYSTEM_SNAPSHOT valid=1',lambda:ui.q.key('esc'))
        ui.q.key('esc')
        time.sleep(.5)
    exercise(arch,'desktop',label,parent,'reboot',location=location,workflow=update,
             expected_slot='A',expected_version='1.3.10',update_folder=media_package/'media'/arch)
    def boot(ui):
        ui.event('SYSTEM_SNAPSHOT valid=1',lambda:ui.q.key('f12'))
        require(f'version={updated_version} slot=B' in ui.guest.wait('\n').decode() and updated_version in ui.snap('system'),'Updated desktop')
        ui.q.key('esc')
        time.sleep(.5)
    exercise(arch,'desktop',label+'-B',label,'reboot',location=location,workflow=boot,expected_slot='B',expected_version=updated_version)


if __name__=='__main__':
    os.umask(0o077)
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('phase',choices=('verify','prepare','preflight'))
    parser.add_argument('arch',nargs='?',choices=('arm64','amd64'))
    args=parser.parse_args()
    if args.phase=='verify': verify_package()
    elif not args.arch: parser.error('Specify the architecture')
    elif args.phase=='prepare': prepare(args.arch)
    else:
        preflight_disk(args.arch)
        desktop(args.arch,'qa-baseline','qa-update')
