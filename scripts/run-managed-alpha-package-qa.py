"""Boot the exact packaged rescue, provision a new image, and test its desktop."""
import argparse
from pathlib import Path
import json
import os
import runpy
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / 'build/managed-alpha-1.3.0-qemu-rc1-tests'
PACKAGE = ROOT / 'build/managed-alpha-1.3.0-qemu-rc1-package'
EVIDENCE = ROOT / 'evidence/managed-alpha-1.3.0-qemu-rc1'
SIGNED = ROOT / 'build/a33-managed-alpha-r1'
HELPERS = runpy.run_path(str(ROOT / 'scripts/run-managed-alpha-qemu.py'))
Guest = HELPERS['Guest']
digest = HELPERS['digest']
CREDENTIALS = ROOT / 'config/c2-credentials.local.json'


def boot_packaged_rescue(arch):
    disk = WORK / arch / 'fresh-installed.img'
    workspace = WORK / arch / 'rescue-work.img'
    rescue = PACKAGE / 'media' / arch / 'managed-alpha-rescue.img'
    evidence = EVIDENCE / arch
    evidence.mkdir(mode=0o700)
    log = evidence / 'packaged-rescue.serial.log'
    keys = json.loads(CREDENTIALS.read_text())[arch]
    assert not disk.stat().st_mode & 0o077 and not workspace.stat().st_mode & 0o077
    with tempfile.TemporaryDirectory(prefix='alpha-package-rescue-', dir='/private/tmp') as tmp:
        drives = (
            '-drive', f'file={workspace.resolve()},format=raw,if=virtio,discard=unmap',
            '-drive', f'file={disk.resolve()},format=raw,if=virtio,discard=unmap,detect-zeroes=unmap',
        )
        guest = Guest(arch, rescue.resolve(), log, Path(tmp), drives, readonly=True)
        try:
            guest.wait('ZUNO_RESCUE# ', timeout=420)
            guest.send("stty -echo; printf '\\nALPHA_RELEASE_RESCUE_READY\\n'")
            guest.wait('\nALPHA_RELEASE_RESCUE_READY')
            HELPERS['check_policies'](guest, SIGNED, ('rescue', 'bootstrap'))
            HELPERS['provision_from_signed_rescue'](guest, arch, SIGNED / arch, keys)
            guest.send(
                'loop=$(losetup --find --show --partscan /work/managed-alpha.img) && '
                'printf "ALPHA_PACKAGE_NOTE_UNLOCK: " && IFS= read -r credential && '
                'printf "%s" "$credential" | cryptsetup open --key-file - "${loop}p6" alpha-qa-state && '
                'unset credential && dmsetup mknodes alpha-qa-state && mkdir /run/alpha-qa-state && '
                'mount /dev/mapper/alpha-qa-state /run/alpha-qa-state && '
                'printf "A3.2 saved note!" >/run/alpha-qa-state/zuno-user/c2-persistence.txt && '
                'chown 996:988 /run/alpha-qa-state/zuno-user/c2-persistence.txt && '
                'chmod 600 /run/alpha-qa-state/zuno-user/c2-persistence.txt && '
                'sync -f /run/alpha-qa-state && umount /run/alpha-qa-state && '
                'cryptsetup close alpha-qa-state && losetup -d "$loop" && '
                'test "$(blockdev --getsize64 /dev/vdc)" = 2889875456 && '
                'test "$(dd if=/dev/vdc bs=1M count=1 status=none | sha256sum | cut -d\' \' -f1)" = '
                '30e14955ebf1352266dc2ff8067e68104607e750abb9d3b36582b8af909fcb58 && '
                'dd if=/work/managed-alpha.img of=/dev/vdc bs=4M conv=fsync status=none && '
                'sync && umount /work && printf "ALPHA_PACKAGED_FRESH_INSTALL_EXPORTED\\n"'
            )
            guest.wait('ALPHA_PACKAGE_NOTE_UNLOCK: ')
            guest.send(keys['disk'])
            guest.wait('ALPHA_PACKAGED_FRESH_INSTALL_EXPORTED', timeout=720)
            guest.shutdown('poweroff -f')
        finally:
            guest.close()
            if any(secret.encode() in log.read_bytes() for secret in keys.values()):
                raise RuntimeError('A disposable credential appeared in the rescue transcript')
    (evidence / 'packaged-rescue.json').write_text(json.dumps({
        'architecture': arch, 'packaged_rescue': str(rescue.relative_to(PACKAGE)),
        'serial_sha256': digest(log), 'fresh_installed_sha256': digest(disk),
        'read_only_rescue': True, 'physical_arm64': 'pending',
    }, indent=2) + '\n')
    return disk


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('arch', choices=('amd64', 'arm64'))
    args = parser.parse_args()
    os.umask(0o077)
    fresh = boot_packaged_rescue(args.arch)
    env = os.environ.copy()
    env['PATH'] = '/opt/homebrew/bin:/usr/bin:/bin:/usr/sbin:/sbin'
    subprocess.run([
        sys.executable, str(ROOT / 'scripts/run-c3-desktop-r2.py'), args.arch, str(fresh),
        str(WORK / args.arch / 'desktop-qa.qcow2'), str(EVIDENCE / args.arch / 'desktop'),
    ], check=True, cwd=ROOT, env=env)
