#!/usr/bin/env python3
"""Exercise production trust refusal and recovery for the frozen RC2 R2 media."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import runpy
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
AUTH = runpy.run_path(str(ROOT/'scripts/run-rc2-authorization.py'))
SIGNED, VERSION, sha = (AUTH[k] for k in ('SIGNED', 'VERSION', 'sha'))
Guest, require = (SIGNED[k] for k in ('Guest', 'require'))
RELEASES = AUTH['RC1'].parent
PACKAGE = RELEASES/'Managed-Alpha-1.3.1-QEMU-RC2-R2'
ENROLLED = RELEASES/'A3.3-alpha-production-enrollment-r1/public-enrollment'
SSL = '/opt/homebrew/opt/openssl@3/bin/openssl'
ARCHES = ('amd64', 'arm64')


def checked(guest, label, command, timeout=180):
    marker = f'RC2_TRUST_{label}'
    guest.send(f'{command}; printf "\\n{marker}_EXIT=%s\\n" "$?"')
    trace = guest.wait(f'{marker}_EXIT=', timeout=timeout)
    # The serial transport may expose the marker and exit code in separate reads.
    tail = guest.log.read_bytes()[guest.offset:]
    if not tail or b'\n' not in tail:
        tail = guest.wait('\n', timeout=10)
    else:
        end = tail.index(b'\n') + 1
        guest.offset += end
        tail = tail[:end]
    code = int(tail.strip())
    return code, trace


def passed(guest, label, command, timeout=180):
    code, trace = checked(guest, label, command, timeout)
    require(code == 0, f'{label} returned {code}; see {guest.log}')
    return trace


def refused(guest, label, command, reason, expected=2, timeout=480):
    code, trace = checked(guest, label, command, timeout)
    require(code == expected and reason.encode() in trace, f'{label} did not refuse for {reason}; see {guest.log}')
    return trace


def certificate_checks(guest, role):
    trust = '/usr/lib/zunoos/trust'
    entries = []
    expected_names = []
    for name in (role, 'bootstrap'):
        files = ('ca.pem', 'crl.pem', 'leaf.pem', 'keyring.pem')
        expected_names += [f'{name}/{item}' for item in files]
        for item in files:
            source = ENROLLED/name/item
            data = (source.read_bytes() if item != 'keyring.pem' else
                    (ENROLLED/name/'ca.pem').read_bytes() + (ENROLLED/name/'crl.pem').read_bytes())
            entries.append(f'{hashlib.sha256(data).hexdigest()}  {trust}/{name}/{item}')
    check = 'printf "%s\\n" ' + ' '.join(f"'{entry}'" for entry in entries) + ' | sha256sum -c -'
    scan = 'find /usr/lib/zunoos/trust -type f -printf "%P\\n" | sort'
    inventory = ' '.join(f"'{name}'" for name in sorted(expected_names + ['enrollment-record.json']))
    return check + f' && test "$({scan})" = "$(printf "%s\\n" {inventory})"'


def stale_epoch(role):
    def time_of(*args):
        line = subprocess.check_output([SSL, *map(str, args)], text=True).strip().split('=', 1)[1]
        return int(datetime.strptime(line, '%b %d %H:%M:%S %Y GMT').replace(tzinfo=timezone.utc).timestamp())

    stale = time_of('crl', '-in', ENROLLED/role/'crl.pem', '-noout', '-nextupdate') + 60
    leaf_expires = time_of('x509', '-in', ENROLLED/role/'leaf.pem', '-noout', '-enddate')
    require(stale < leaf_expires, 'No isolated stale-CRL window before the leaf expires')
    return stale


def deploy_fixtures(arch, share, index):
    def clone(source, dest):
        subprocess.run(['/bin/cp', '-c', str(source), str(dest)], check=True)

    other = next(name for name in ARCHES if name != arch)
    for target_arch, name in ((arch, 'valid.raucb'), (other, 'wrong-arch.raucb')):
        relative = f'media/{target_arch}/managed-alpha-update.raucb'
        row = next(item for item in index['artifacts'] if item['path'] == relative)
        source = PACKAGE/relative
        require(source.stat().st_size == row['bytes'] and sha(source) == row['sha256'], 'Update changed since signing')
        clone(source, share/name)
    clone(VERSION['R2']/arch/'construction.raucb', share/'foreign.raucb')
    clone(share/'valid.raucb', share/'damaged.raucb')
    with (share/'damaged.raucb').open('r+b') as stream:
        stream.seek(1024**2)
        byte = stream.read(1)
        require(len(byte) == 1, 'Cannot prepare integrity test fixture')
        stream.seek(-1, 1)
        stream.write(bytes([byte[0] ^ 1]))


def check_slots(arch, scratch, evidence, media, index):
    source = VERSION['RC1']/arch/'fresh-installed.img'
    payload = VERSION['R2']/arch/'managed-alpha.squashfs'
    update = media['architectures'][arch]['updates']
    require(sha(payload) == update['root_sha256'], 'QA root differs from the candidate signed update')
    image = SIGNED['seed_slots'](arch, scratch)
    for slot in ('A', 'B'):
        VERSION['write_root_slot'](source, payload, image, scratch, slot)
    share = scratch/'fixtures'
    share.mkdir()
    deploy_fixtures(arch, share, index)
    return exercise_slots(arch, scratch, evidence, image, payload, update, share, '1.3.1')


def exercise_slots(arch, scratch, evidence, image, payload, update, share, version):
    extras = ('-device', 'virtio-gpu-pci,xres=1024,yres=768',
              '-device', 'qemu-xhci', '-device', 'usb-kbd', '-device', 'usb-tablet', '-virtfs',
              f'local,path={share},mount_tag=rc2-trust,security_model=none,readonly=on')
    if arch == 'arm64':
        dtb = scratch/'wake.dtb'
        runpy.run_path(str(ROOT/'scripts/prepare-arm64-uefi-rtc-dtb.py'))['prepare_dtb'](dtb)
        extras += ('-dtb', str(dtb))
    keys = json.loads((ROOT/'config/c2-credentials.local.json').read_bytes())[arch]
    results = {}
    for slot in ('A', 'B'):
        work = scratch/slot
        work.mkdir()
        log = evidence/f'{arch}-slot-{slot}.serial.log'
        guest = Guest(arch, image, log, work, extras, image_format='qcow2',
                      arm_device_tree=arch == 'arm64')
        try:
            guest.wait(f'ZUNO_M9 GRUB_SELECT slot={slot}', keys['disk'])
            guest.wait(f'ZUNO_M9 HEALTHY slot={slot} version={version} ', keys['disk'])
            guest.send("stty -echo; printf '\nRC2_TRUST_CONSOLE_READY\n'")
            guest.wait('\nRC2_TRUST_CONSOLE_READY')
            config = ('compatible=zunoos-managed-alpha-'+arch+'-update', 'bundle-formats=verity',
                      'min-bundle-version=1.0.0', 'path=/usr/lib/zunoos/trust/update/keyring.pem',
                      'check-purpose=codesign', 'check-crl=true', 'allow-partial-chain=false',
                      'use-bundle-signing-time=false')
            cmd = ' && '.join(f"grep -Fx '{line}' /etc/rauc/system.conf" for line in config)
            passed(guest, 'POLICY', certificate_checks(guest, 'update') + ' && ' + cmd
                   + " && findmnt -n -o OPTIONS / | grep -Eq '(^|,)ro(,|$)'"
                     " && findmnt -n -o OPTIONS /state | grep -Eq '(^|,)rw(,|$)'")
            root_checks = [SIGNED['slot_check'](number, payload.stat().st_size, update['root_sha256'])
                           for number in (4, 5)]
            passed(guest, 'BEFORE',
                   ' && '.join(root_checks + [
                       'sha256sum /dev/vda4 /dev/vda5 > /run/rc2-slot-before',
                       'sha256sum /boot-state/grub/grubenv > /run/rc2-boot-before',
                       'mount -t 9p -o ro,trans=virtio,version=9p2000.L,msize=1048576 rc2-trust /state/inbox',
                       'date +%s >/run/rc2-clock',
                   ]), timeout=480)
            cases = (('FOREIGN', 'foreign.raucb', 'cms-chain-signature-time-crl'),
                     ('WRONG_ARCH', 'wrong-arch.raucb', 'architecture-domain-role'),
                     ('DAMAGED', 'damaged.raucb', 'child-verification')) if slot == 'A' else (
                      ('VERSION_CLOCK', 'valid.raucb', 'unusable-clock'),
                      ('STALE_CRL', 'valid.raucb', 'cms-chain-signature-time-crl'),
                   )
            for label, filename, reason in cases:
                if label == 'VERSION_CLOCK':
                    passed(guest, 'CLOCK_EARLY', 'date -u -s @1650000000')
                elif label == 'STALE_CRL':
                    passed(guest, 'CLOCK_STALE', f'date -u -s @{stale_epoch("update")}')
                command = (
                    f'/usr/lib/zunoos/zuno-update stage {filename}; result=$?; '
                    'while [ "$result" = 75 ]; do sleep 1; /usr/lib/zunoos/zuno-update stage-status; result=$?; done; '
                    '(exit "$result")'
                )
                trace = refused(guest, label, command, reason, expected=1)
                require(b'TRUST_REFUSED inactive_slot_untouched=1' in trace and b'TRUST_VERIFIED' not in trace,
                        f'{label} reached the installer')
                passed(guest, 'STAGING_CLEAN', 'test ! -e /state/rauc/local-candidate.raucb')
            if slot == 'B':
                passed(guest, 'CLOCK_RESTORED', 'date -u -s "@$(cat /run/rc2-clock)"')
            check = ('umask 077 && cp /state/inbox/valid.raucb /state/rauc/local-candidate.raucb && '
                     '/usr/lib/zunoos/zuno-trust verify-staged && rm /state/rauc/local-candidate.raucb')
            trace = passed(guest, 'VALID', check, timeout=480)
            require(f'ZUNO_TRUST VERIFIED manifest_sha256={update["manifest_sha256"]} payload_verity=1'.encode() in trace,
                    'Production updater did not authenticate the restored valid candidate')
            passed(guest, 'UNCHANGED',
                   'sha256sum -c /run/rc2-slot-before && sha256sum -c /run/rc2-boot-before && '
                   'test "$(cat /var/lib/zuno-user/c2-persistence.txt)" = "A3.2 saved note!" && umount /state/inbox',
                   timeout=480)
            if slot == 'A':
                passed(guest, 'BOOT_B', "grub-editenv /boot-state/grub/grubenv set 'ORDER=B A' 'B_OK=1' 'B_TRY=0'")
            guest.shutdown('sync; systemctl poweroff')
        finally:
            guest.close()
        SIGNED['credentials_absent'](log, keys)
        results[slot] = {'cases': {label: reason for label, _, reason in cases},
                         'policy_and_production_verifier': 'passed', 'both_slots_and_boot_state_preserved': True,
                         'serial_sha256': sha(log)}
        print(arch, f'slot {slot} trust checks passed', flush=True)
    return results


def check_rescue(arch, scratch, evidence, index):
    relative = f'media/{arch}/managed-alpha-rescue.img'
    image = PACKAGE/relative
    row = next(entry for entry in index['artifacts'] if entry['path'] == relative)
    require(image.stat().st_size == row['bytes'] and sha(image) == row['sha256'], 'Unexpected rescue image')
    stale = datetime.fromtimestamp(stale_epoch('rescue'), timezone.utc).strftime('%Y-%m-%dT%H:%M:%S')
    logs = {}
    for phase in ('stale', 'current'):
        work = scratch/f'rescue-{phase}'
        work.mkdir()
        log = evidence/f'{arch}-rescue-{phase}.serial.log'
        clock = ('-rtc', f'base={stale},clock=host') if phase == 'stale' else ()
        guest = Guest(arch, image, log, work, clock, readonly=True)
        try:
            guest.wait('ZUNO_RESCUE# ', timeout=420)
            guest.send("stty -echo; printf '\nRC2_TRUST_RESCUE_READY\n'")
            guest.wait('\nRC2_TRUST_RESCUE_READY')
            passed(guest, 'RESCUE_POLICY', certificate_checks(guest, 'rescue')
                   + ' && test "$(blockdev --getro /dev/vda)" = 1')
            if phase == 'stale':
                trace = refused(guest, 'RESCUE_STALE', 'zuno-provision --help', 'cms-chain-signature-time-crl')
                require(b'Usage: zuno-provision' not in trace and b'Passphrase' not in trace,
                        'Rescue reached the provisioner with stale trust')
            else:
                trace = passed(guest, 'RESCUE_CURRENT_RESTORED', '/usr/bin/zuno-rescue-verify verify-rescue-pin')
                require(f'RESCUE_PIN_VERIFIED arch={arch}'.encode() in trace, 'Production rescue pin did not validate')
            guest.shutdown('sync; poweroff -f')
        finally:
            guest.close()
        logs[phase] = sha(log)
    print(arch, 'production rescue trust checks passed', flush=True)
    return {'read_only': True, 'stale_crl_refused_before_provisioning': True,
            'production_pin_verified_after_clock_restore': True, 'serial_sha256': logs,
            'stale_virtual_rtc_utc': stale}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--evidence', type=Path, required=True)
    parser.add_argument('--arch', choices=ARCHES, action='append')
    parser.add_argument('--target', choices=('all', 'slots', 'rescue'), default='all')
    args = parser.parse_args()
    require(args.work.resolve().is_relative_to(RELEASES) and args.work.stat().st_mode & 0o077 == 0,
            'Use a private work directory on Macintosh HD2')
    media = AUTH['signed_r2_evidence']()
    index = json.loads((PACKAGE/'release-index.json').read_bytes())
    args.evidence.mkdir(mode=0o700)

    def run(arch):
        print(arch, 'Preparing signed policy checks', flush=True)
        with tempfile.TemporaryDirectory(prefix=f'rc2-trust-{arch}-', dir=args.work) as temp:
            scratch = Path(temp)
            results = {}
            if args.target in ('all', 'slots'):
                results['slots'] = check_slots(arch, scratch, args.evidence, media, index)
            if args.target in ('all', 'rescue'):
                results['rescue'] = check_rescue(arch, scratch, args.evidence, index)
        record = {'architecture': arch, 'signed_index_sha256': AUTH['R2_INDEX_SHA'],
                  'root_sha256': media['architectures'][arch]['updates']['root_sha256'],
                  'physical_arm64': 'pending', **results}
        (args.evidence/f'{arch}-trust.json').write_text(json.dumps(record, indent=2) + '\n')

    with ThreadPoolExecutor(max_workers=2) as pool:
        list(pool.map(run, args.arch or ARCHES))


if __name__ == '__main__':
    main()
