#!/usr/bin/env python3
"""Verify account, session, and sleep refusal on the exact RC2 root payloads."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import runpy
import shutil
import struct
import tempfile
import time
import zlib

ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / 'build/managed-alpha-rc2-r1'
RC1 = Path('/Volumes/Macintosh HD2/ZunoOS/releases/Managed-Alpha-1.3.0-QEMU-RC1')
ARCHES = ('amd64', 'arm64')
DESKTOP = runpy.run_path(str(ROOT/'scripts/run-alpha-session-desktop.py'))
SLEEP = runpy.run_path(str(ROOT/'scripts/run-alpha-session-gate.py'))
VERSION = runpy.run_path(str(ROOT/'scripts/run-rc2-version.py'))
SIGNED = VERSION['SIGNED']
sha = DESKTOP['sha']
R2_INDEX_SHA = 'f547b625903bde2093d136929cfb8b1b961b2c943f5adaf058a4737c25696ccc'
ENROLLMENT_SHA = '189ee654bab36148aa6c57502290cc6ce54235b9250d795d1ad2dd3be06b76f5'
R2_CMS_SHA = '8938576e3b27062164df79d51525bc98ae082a7e375ea6a7b573cacc3f78f3ac'


def add_qa_boot(arch, image):
    with image.open('r+b') as disk:
        disk.seek(512)
        header = disk.read(512)
        address, count, width, checksum = struct.unpack_from('<QIII', header, 72)
        if header[:8] != b'EFI PART' or (count, width) != (128, 128):
            raise ValueError('Unsupported test image layout')
        disk.seek(address * 512)
        table = disk.read(count * width)
        row = table[2*width:3*width]
        if zlib.crc32(table) != checksum or row[56:].decode('utf-16le').rstrip('\0') != 'ZUNOBOOT':
            raise ValueError('Missing or invalid boot-state partition')
        first, last = struct.unpack_from('<QQ', row, 32)
        length = (last - first + 1) * 512
        if not 0 < length <= 128 * 1024**2:
            raise ValueError('Invalid boot-state partition length')
        original = BUILD / arch / 'qa-boot.original.ext2'
        replacement = BUILD / arch / 'qa-boot.ext2'
        disk.seek(first * 512)
        if disk.read(length) != original.read_bytes() or replacement.stat().st_size != length:
            raise ValueError('QA boot partition differs from the verified RC1 input')
        disk.seek(first * 512)
        with replacement.open('rb') as payload:
            shutil.copyfileobj(payload, disk, 4 * 1024**2)


def session_checks(arch, output, extended, arm_rtc):
    keys = json.loads((ROOT/'config/c2-credentials.local.json').read_text())[arch]
    results = []
    arm_alarm = None

    def authorization(phase, qmp, log, action, wait, login, capture, send, type_text):
        nonlocal arm_alarm
        def check(step):
            action(f'ZUNO_RC2_AUTH_{step}_PASS', lambda: send(f'sh /run/rc2-qa/authorize-rc2.sh {step}'))
            results.append(step)

        if phase == 'greeter':
            wait('root@zunoos:/#')
            action('ZUNO_RC2_AUTH_READY', lambda: send(
                "stty -echo && mkdir /run/rc2-qa && "
                "mount -t 9p -o ro,trans=virtio,version=9p2000.L rc2-qa /run/rc2-qa && "
                "printf '\nZUNO_RC2_''AUTH_READY\n'"
            ))
            check('prelogin')
            if extended:
                check('sleep-capabilities')
            for state in ('locked-account', 'expired-account'):
                check(state)
                type_text(keys['login'])
                action('AUTH_DENIED', lambda: qmp.key('ret'))
                qmp.key('esc')
                check('restore-account')
            return

        check('active')
        check('no-ack')
        if qmp.execute('query-status')['status'] != 'running':
            raise ValueError(f'{arch} QEMU did not remain awake after missing lock acknowledgement')
        lock_count = log.count(b'LOCK_MAPPED')
        check('hold')
        wait('LOCK_MAPPED', lock_count + 1)
        offset = len(log)
        type_text(keys['login'])
        qmp.key('ret')
        time.sleep(1)
        if b'UNLOCKED' in log[offset:] or b'AUTH_SUCCESS' in log[offset:]:
            raise ValueError(f'{arch} unlocked while the guard was active')
        results.append('correct-password-blocked-while-guard-held')
        capture('guard-held')
        check('release')
        login()
        results.append('pam-unlock-after-guard-release')
        cleanup = log.count(b'CLEANUP_COMPLETE')
        greeter = log.count(b'GREETER_FRAME')
        check('crash-owner')
        wait('CLEANUP_COMPLETE', cleanup + 1)
        wait('GREETER_FRAME', greeter + 1)
        check('closed')
        login()
        check('relogin')
        if extended and not arm_rtc:
            action('ZUNO_RC2_AUTH_SHARE_CLOSED', lambda: send(
                "umount /run/rc2-qa && printf '\nZUNO_RC2_AUTH_''SHARE_CLOSED\n'"
            ))
        if arm_rtc:
            def arm_alarm():
                check('arm-rtc-arm')
                action('ZUNO_RC2_AUTH_SHARE_CLOSED', lambda: send(
                    "umount /run/rc2-qa && echo ZUNO_RC2_AUTH_''SHARE_CLOSED"))
                if b'ZUNO_RC2_ARM_RTC_ARMED' not in log:
                    raise SLEEP['IncompleteWake']('The emulated RTC has no usable wake alarm')

    sleep_result = {}

    def suspend(qmp, log, action, wait, login, capture):
        machine = qmp.execute('query-current-machine')
        if machine['wakeup-suspend-support'] or arch == 'amd64' or arm_rtc:
            sleep_result.update(SLEEP['exercise'](
                arch, output, qmp, log, action, wait, login, capture, before_suspend=arm_alarm,
            ))
            required = ('resumed_from_kernel_suspend', 'locked_before_suspend_entry',
                        'guard_acknowledged', 'wrong_password_after_suspend')
            if not all(sleep_result.get(key) for key in required) or (arch == 'amd64' and not sleep_result['qmp_wakeup']):
                raise ValueError(f'{arch} suspend and unlock did not satisfy the release checks')
        else:
            sleep_result.update({'wake_supported': False, 'resumed_from_kernel_suspend': False,
                                 'status': 'RTC wake is exercised separately by run-rc2-arm64-wake.py'})

    return authorization, suspend, results, sleep_result


def run(arch, private, evidence, proof, r2, arm_rtc):
    print(arch, 'Checking the installed QA base and candidate root', flush=True)
    source = VERSION['RC1']/arch/'fresh-installed.img' if r2 else private/f'{arch}.img'
    expected = proof['architectures'][arch]['rescue']['fresh_installed_sha256']
    if sha(source) != expected or source.stat().st_mode & 0o077:
        raise ValueError(f'{arch} test disk differs from the RC1 provisioning evidence')
    if r2:
        payload = VERSION['R2']/arch/'managed-alpha.squashfs'
        rc2_root = r2['architectures'][arch]['updates']['root_sha256']
        if sha(payload) != rc2_root:
            raise ValueError(f'{arch} root differs from the signed A/B evidence')
    else:
        add_qa_boot(arch, source)
        patched = ROOT/'build/alpha-session-gate-r1'/arch
        rc2_root = (BUILD/arch/'expected-root.txt').read_text().split()[0]
        if (patched/'roots.sha256').read_text().splitlines()[1].split()[0] != rc2_root:
            raise ValueError(f'{arch} lock-fix source differs from the RC2 root')
        SLEEP['replace_slot_a'](source, patched)
    output = evidence / arch
    authorization, suspend, results, sleep_result = session_checks(arch, output, bool(r2), arm_rtc)
    with tempfile.TemporaryDirectory(prefix=f'rc2-qa-{arch}-', dir=private) as temporary:
        work = Path(temporary)
        share = work/'share'
        share.mkdir(mode=0o700)
        shutil.copy2(ROOT/'tests/alpha-session/authorize-rc2.sh', share/'authorize-rc2.sh')
        fixture = ROOT/f'build/a23-r1-{arch}/tools-v10/probe'
        shutil.copy2(fixture, share/'probe')
        if r2:
            image = SIGNED['seed_slots'](arch, work)
            image.chmod(0o600)
            VERSION['write_slot_a'](source, payload, image, work)
        else:
            image = source
        dtb = None
        if r2 and arch == 'arm64' and not arm_rtc:
            dtb = work/'wake.dtb'
            prepare_dtb = runpy.run_path(str(ROOT/'scripts/prepare-arm64-uefi-rtc-dtb.py'))['prepare_dtb']
            prepare_dtb(dtb)
        DESKTOP['run'](arch, image, work/'run.qcow2', output, authorization=authorization, qa_share=share,
                       exercise=suspend if r2 else None, image_format='qcow2' if r2 else 'raw',
                       arm_wake_dtb=dtb)
        proof_sha = sha(share/'probe')
    serial = output/'desktop.serial.log'
    content = serial.read_bytes()
    for marker in (b'ZUNO_ALPHA_SLEEP_LOCK_REFUSED', b'A22_PORTAL_GENERATION_REFUSED',
                   b'ZUNO_ALPHA_SLEEP_LOCK_CONFIRMED', b'CLEANUP_COMPLETE'):
        if marker not in content:
            raise ValueError(f'{arch} authorization trace is missing {marker!r}')
    if r2 and b'ZUNO_M9 HEALTHY slot=A version=1.3.1 ' not in content:
        raise ValueError(f'{arch} QA boot did not report version 1.3.1')
    record = {
        'architecture': arch, 'rc2_root_sha256': rc2_root, 'rc1_installed_sha256': expected,
        'authorization_checks': results, 'serial_sha256': sha(serial),
        'a2_3_probe_sha256': proof_sha, 'qa_debug_boot_only': True, 'physical_arm64': 'pending',
    }
    if r2:
        record.update({'revision': 'r2', 'signed_index_sha256': R2_INDEX_SHA, 'suspend': sleep_result,
                       'uefi_rtc_profile': dtb is not None})
    (output/'authorization.json').write_text(json.dumps(record, indent=2) + '\n')
    print(arch, 'RC2_AUTHORIZATION_PASS', flush=True)


def signed_r2_evidence():
    releases = RC1.parent
    package = releases/'Managed-Alpha-1.3.1-QEMU-RC2-R2'
    archive = package.with_name(package.name+'-Signed-Index-Verified')
    index, cms = package/'release-index.json', archive/'release-index.cms'
    if sha(index) != R2_INDEX_SHA or sha(cms) != R2_CMS_SHA:
        raise ValueError('Unexpected RC2 revision 2 index or CMS')
    verifier = runpy.run_path(str(ROOT/'scripts/verify-managed-alpha-release.py'))
    verifier['check_index_bytes'](
        '/opt/homebrew/opt/openssl@3/bin/openssl', index.read_bytes(), cms.read_bytes(),
        releases/'A3.3-alpha-production-enrollment-r1/public-enrollment', ENROLLMENT_SHA,
    )
    name = 'evidence/signed-media/verified-results.json'
    row = next(item for item in json.loads(index.read_bytes())['artifacts'] if item['path'] == name)
    if sha(package/name) != row['sha256']:
        raise ValueError('Media evidence differs from the authenticated release index')
    record = json.loads((package/name).read_bytes())
    if record['revision'] != 'r2':
        raise ValueError('Unexpected signed media revision')
    return record


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--private', type=Path, required=True)
    parser.add_argument('--evidence', type=Path, required=True)
    parser.add_argument('--arch', choices=ARCHES, action='append')
    parser.add_argument('--revision', choices=('r1', 'r2'), default='r1')
    parser.add_argument('--arm-rtc', action='store_true', help='Try the emulated RTC wake alarm on ARM64')
    args = parser.parse_args()
    if args.arm_rtc and (args.arch != ['arm64'] or args.revision != 'r2'):
        parser.error('--arm-rtc requires --revision r2 --arch arm64')
    scratch_parent = RC1.parent if args.revision == 'r2' else Path('/private/tmp')
    if not args.private.resolve().is_relative_to(scratch_parent) or args.private.stat().st_mode & 0o077:
        parser.error(f'Expected a private test directory under {scratch_parent}')
    index = RC1/'release-index.json'
    if sha(index) != SLEEP['INDEX_SHA256']:
        parser.error('Unexpected RC1 index')
    expected = next(row['sha256'] for row in json.loads(index.read_bytes())['artifacts']
                    if row['path'] == 'evidence/exact-candidate-qemu.json')
    proof = RC1/'evidence/exact-candidate-qemu.json'
    if sha(proof) != expected:
        parser.error('RC1 install provenance differs from release index')
    source = json.loads(proof.read_bytes())
    r2 = signed_r2_evidence() if args.revision == 'r2' else None
    with ThreadPoolExecutor(max_workers=2) as pool:
        list(pool.map(lambda arch: run(arch, args.private, args.evidence, source, r2, args.arm_rtc),
                      args.arch or ARCHES))


if __name__ == '__main__':
    main()
