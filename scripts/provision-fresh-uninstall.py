"""Provision a native desktop-profile test disk with pinned installers and user fixtures."""
import argparse
import io
import json
import os
from pathlib import Path
import runpy
import subprocess
import tarfile
import tempfile
import zipfile

scripts = Path(__file__).resolve().parent
support = runpy.run_path(str(scripts / 'storage-profile-rescue.py'))
host = support['h']
reports = host['build'] / 'fresh-uninstall-r1'
disks = Path('/Volumes/Seagate/ZunoOS-fresh-uninstall-r1')


def provision(arch):
    os.umask(0o077)
    work = disks / arch
    out = reports / arch / 'provision'
    work.mkdir(parents=True, exist_ok=True)
    out.mkdir(parents=True)
    root, root_hash, _ = host['authenticate'](arch)
    stage = json.loads((support['reports'] / f'{arch}-stage-r2/receipt.json').read_bytes())
    rescue = Path(stage['media'])
    if support['sha'](rescue) != stage['media_sha256']:
        raise ValueError('Engineering rescue checksum mismatch')
    keys = json.loads((scripts.parent / 'config/c2-credentials.local.json').read_bytes())[arch]
    destination = work / 'fresh.qcow2'
    if destination.exists():
        raise FileExistsError(destination)
    size = 8900 << 20
    with tempfile.TemporaryDirectory(dir=work) as directory:
        tmp = Path(directory)
        (tmp / 'rescue-template-pin.txt').symlink_to(host['evidence'] / 'Offline-Signing' / f'{arch}-rescue-template-pin.txt')
        (tmp / 'managed-alpha.squashfs').symlink_to(root)
        workspace = tmp / 'workspace.qcow2'
        for path, capacity in [(workspace, 16 << 30), (destination, size)]:
            subprocess.run(['qemu-img','create','-q','-f','qcow2',path,str(capacity)], check=True)
        fixtures = [
            (host['build'] / 'desktop-app-integration-r1/third-party-apk-r1/media/Notepad-3.0.6.apk',
             '9184fd374c00d5b1246d0073750e13a9fd759c68fe8e4ba1b73be0c5d2e9b2d0')]
        if arch == 'amd64':
            exe = host['build'] / 'guided-7zip-r1/fixtures/7z2606-x64.exe'
            fixtures.append((exe, json.loads((scripts.parent / 'config/windows/app.lock.json').read_bytes())['sha256']))
            sample = tmp / 'maple.zip'
            with zipfile.ZipFile(sample, 'x') as archive:
                archive.writestr('maple.txt', 'ZunoOS desktop profile archive retention\n')
            fixtures.append((sample, support['sha'](sample)))
        control = tmp / 'personal.txt'
        control.write_text(f'Personal control file on {arch}\n')
        fixtures.append((control, support['sha'](control)))
        archive = tmp / 'fixtures.tar'
        hashes = {}
        with tarfile.open(archive, 'w') as output:
            for path, digest in fixtures:
                if support['sha'](path) != digest:
                    raise ValueError(f'Fixture checksum mismatch: {path.name}')
                hashes[path.name] = digest
                output.add(path, arcname=path.name)
            checksum = ''.join(f'{value}  {key}\n' for key, value in hashes.items()).encode()
            info = tarfile.TarInfo('SHA256SUMS')
            info.size = len(checksum)
            output.addfile(info, io.BytesIO(checksum))
        devices = support['disk_args'](workspace,'qcow2','uninstall-work') + support['disk_args'](destination,'qcow2','uninstall-export') + support['disk_args'](archive,'raw','fixtures',True)
        log = out / 'rescue.log'
        guest = support['Guest'](arch,rescue,log,tmp,devices,readonly=True,image_format='qcow2',prioritize_os_disk=True)
        try:
            support['prompt'](guest)
            support['check'](guest,'test "$(cat /sys/block/vdb/serial)" = uninstall-work; test -z "$(blkid /dev/vdb)"; mkfs.ext4 -q -m 0 /dev/vdb; mount /dev/vdb /work')
            host['guest_api']['provision_from_signed_rescue'](guest,arch,tmp,keys,expected_version='1.3.10',desktop_storage=True)
            command = ('set -e; test "$(cat /sys/block/vdc/serial)" = uninstall-export; test "$(cat /sys/block/vdd/serial)" = fixtures; '
                       'test "$(blockdev --getsize64 /dev/vdc)" = 9332326400; mkdir /run/fixtures /run/state; cd /run/fixtures; tar xf /dev/vdd; sha256sum -c SHA256SUMS; '
                       'loop=$(losetup --find --show --partscan /work/managed-alpha.img); udevadm settle; test "$(blockdev --getsize64 ${loop}p6)" = 6979321856; '
                       'echo QA_UNLOCK; IFS= read -r key; printf %s "$key" | cryptsetup open --key-file - "${loop}p6" fixturestate; unset key; mount /dev/mapper/fixturestate /run/state; '
                       'test -f /run/state/installation-complete; test ! -e /run/state/zuno-apk-registry/notepad; test ! -e /run/state/zuno-windows/.installed; '
                       'for f in *.apk *.exe personal.txt; do test -f "$f" || continue; cp "$f" /run/state/zuno-user/; chown --reference=/run/state/zuno-user "/run/state/zuno-user/$f"; chmod 600 "/run/state/zuno-user/$f"; cmp "$f" "/run/state/zuno-user/$f"; done; '
                       'if test -f maple.zip; then dir=/run/state/zuno-windows/prefix/drive_c/work; mkdir -p "$dir"; cp maple.zip "$dir/"; chown -R 992:992 /run/state/zuno-windows; cmp maple.zip "$dir/maple.zip"; fi; '
                       'umount /run/state; cryptsetup close fixturestate; losetup -d "$loop"; dd if=/work/managed-alpha.img of=/dev/vdc bs=4M conv=sparse,notrunc,fsync status=none; cmp /work/managed-alpha.img /dev/vdc; echo FRESH_EXPORT_OK')
            guest.send('(' + command + '); echo FIXTURE_RC=$?')
            guest.wait('QA_UNLOCK',timeout=150)
            guest.send(keys['disk'])
            guest.wait('FRESH_EXPORT_OK',timeout=1800)
            guest.wait('FIXTURE_RC=0')
            guest.shutdown('sync; umount /work && poweroff -f')
        finally:
            guest.close()
            runpy.run_path(str(scripts/'run-rc2-signed.py'))['credentials_absent'](log,keys)
    destination.chmod(0o400)
    (out/'verified.json').write_text(json.dumps(dict(arch=arch, disk=str(destination), disk_sha256=support['sha'](destination), root_sha256=root_hash,
        profile='desktop', state_mib=6656, fixtures=hashes, rescue_sha256=stage['media_sha256'], log_sha256=support['sha'](log)),indent=2)+'\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('arch', choices=['arm64','amd64'])
    provision(parser.parse_args().arch)
