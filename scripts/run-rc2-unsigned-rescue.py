#!/usr/bin/env python3
"""Boot the unsigned RC2 rescue media read-only and check its provisioning barrier."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import re
import runpy
import tempfile

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT/'build/managed-alpha-rc2-r1'
TRUST = ROOT/'build/a33-managed-alpha-r1'
HELPERS = runpy.run_path(str(ROOT/'scripts/run-managed-alpha-qemu.py'))


def check(arch, evidence, revision):
    directory = WORK.with_name(f'managed-alpha-rc2-{revision}')/arch
    image = directory/'managed-rescue-signing-pending.img'
    pin = (directory/'rescue-template-pin.txt').read_text().splitlines()
    if len(pin) != 2 or pin[0] != 'ZUNO_RESCUE_PIN_V1' or not re.fullmatch(arch + r' [a-f0-9]{64}', pin[1]):
        raise ValueError('Malformed RC2 rescue pin')
    output = evidence/arch
    output.mkdir(parents=True)
    log = output/'unsigned-rescue.serial.log'
    with tempfile.TemporaryDirectory(prefix='rc2-unsigned-rescue-', dir='/private/tmp') as directory:
        guest = HELPERS['Guest'](arch, image.resolve(), log, Path(directory), readonly=True)
        try:
            guest.wait('ZUNO_RESCUE# ', timeout=420)
            guest.send("stty -echo && printf '\nRC2_RESCUE_SHELL_READY\n'")
            guest.wait('\nRC2_RESCUE_SHELL_READY')
            HELPERS['check_policies'](guest, TRUST, ('rescue', 'bootstrap'))
            guest.send(
                f"test \"$(cat /etc/zunoos/install-source.pin)\" = '{pin[1]}' && "
                "test ! -e /etc/zunoos/install-source.pin.cms && "
                "printf 'RC2_RESCUE_PIN_STAGED\n'"
            )
            guest.wait('RC2_RESCUE_PIN_STAGED')
            if revision in ('r2','r3'):
                guest.send(
                    'loop=$(losetup --read-only --find --show --partscan /payload/install-template.img) && '
                    'mkdir /run/rc2-version && '
                    'for slot in 4 5; do '
                    'mount -t squashfs -o ro "${loop}p$slot" /run/rc2-version || break; '
                    'version=$(cat /run/rc2-version/usr/lib/zunoos/system-version); '
                    'umount /run/rc2-version && test "$version" = 1.3.1 || break; '
                    'printf "RC2_RESCUE_SLOT_%s_VERSION=%s\n" "$slot" "$version"; done; '
                    'losetup -d "$loop"'
                )
                guest.wait('RC2_RESCUE_SLOT_4_VERSION=1.3.1')
                guest.wait('RC2_RESCUE_SLOT_5_VERSION=1.3.1')
            guest.send("zuno-provision --help; printf 'RC2_RESCUE_UNSIGNED_EXIT=%s\n' \"$?\"")
            denial = guest.wait('RC2_RESCUE_UNSIGNED_EXIT=2')
            if b'ZUNO_TRUST REFUSED file-open' not in denial or b'Usage: zuno-provision' in denial:
                raise ValueError(f'{arch} unsigned rescue reached provisioning')
            guest.shutdown('poweroff -f')
        finally:
            guest.close()
    (output/'unsigned-rescue.json').write_text(json.dumps({
        'architecture': arch, 'image_sha256': HELPERS['digest'](image),
        'template_sha256': pin[1].split()[1], 'readonly': True,
        'unsigned_provisioning': 'refused', 'serial_sha256': HELPERS['digest'](log),
        'revision': revision, 'template_slot_version': '1.3.1' if revision in ('r2','r3') else None,
        'physical_arm64': 'pending',
    }, indent=2) + '\n')
    print(arch, 'RC2_UNSIGNED_RESCUE_PASS', flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--evidence', type=Path, required=True)
    parser.add_argument('--arch', choices=('amd64', 'arm64'), action='append')
    parser.add_argument('--revision', choices=('r1', 'r2', 'r3'), default='r1')
    args = parser.parse_args()
    with ThreadPoolExecutor(max_workers=2) as pool:
        list(pool.map(lambda a: check(a, args.evidence, args.revision), args.arch or ('amd64', 'arm64')))


if __name__ == '__main__':
    main()
