#!/usr/bin/env python3
"""Publish the locally verified Managed Alpha RC2 offline signing request."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
HD2 = Path('/Volumes/Macintosh HD2/ZunoOS')
BUILD = HD2/'build/managed-alpha-rc2-r1'
PACKET = HD2/'releases/Managed-Alpha-1.3.1-QEMU-RC2-Offline-Signing'
RESULTS = 'Managed-Alpha-RC2-Authorization-Results.txt'
PRECEDING = HD2/'releases/A3.3-managed-alpha-signing-r2/signing-request.json'
ENROLLMENT_PATH = HD2/'releases/A3.3-alpha-production-enrollment-r1/public-enrollment/enrollment.txt'
ARCHES = ('amd64', 'arm64')
OPENSSL = '/opt/homebrew/opt/openssl@3/bin/openssl'


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def load(path):
    return json.loads(path.read_bytes())


def require(check, reason):
    if not check:
        raise ValueError(reason)


def verified(arch, authorization, rescue):
    tested = authorization/arch
    rescue_test = rescue/arch
    auth_record = load(tested/'authorization.json')
    rescue_record = load(rescue_test/'unsigned-rescue.json')
    require(auth_record['architecture'] == rescue_record['architecture'] == arch
            and auth_record['physical_arm64'] == rescue_record['physical_arm64'] == 'pending'
            and auth_record['serial_sha256'] == sha(tested/'desktop.serial.log')
            and rescue_record['serial_sha256'] == sha(rescue_test/'unsigned-rescue.serial.log'),
            f'{arch} evidence checksum or identity mismatch')
    require(auth_record['authorization_checks'] == [
        'prelogin', 'locked-account', 'restore-account', 'expired-account', 'restore-account',
        'active', 'no-ack', 'hold', 'correct-password-blocked-while-guard-held', 'release',
        'pam-unlock-after-guard-release', 'crash-owner', 'closed', 'relogin',
    ], f'{arch} authorization matrix is incomplete')
    serial = (tested/'desktop.serial.log').read_bytes()
    for marker in (b'ZUNO_ALPHA_SLEEP_LOCK_REFUSED', b'ZUNO_ALPHA_SLEEP_LOCK_CONFIRMED',
                   b'A22_PORTAL_GENERATION_REFUSED', b'ZUNO_RC2_AUTH_relogin_PASS',
                   b'reboot: Power down'):
        require(marker in serial, f'{arch} authorization checkpoint missing: {marker!r}')
    runtime = load(tested/'runtime.json')
    for name, screenshot in runtime['screenshots'].items():
        require(sha(tested/f'{name}.png') == screenshot['png_sha256'], f'{arch} screenshot mismatch')
    artifacts = BUILD/arch
    root = artifacts/'managed-alpha.squashfs'
    require(auth_record['rc2_root_sha256'] == (artifacts/'expected-root.txt').read_text().split()[0],
            f'{arch} staged root differs from the QEMU input')
    template = load(artifacts/'template-verification.json')
    require(set(template) == {'ordinary-a', 'ordinary-b'}, 'Expected both template slots')
    for row in template.values():
        require(row == {'root_sha256': auth_record['rc2_root_sha256'], 'root_bytes': root.stat().st_size,
                       'unused_tail_zero': True}, f'{arch} rescue template differs from the tested root')
    manifest = (artifacts/'update-manifest.raucm').read_bytes().splitlines()
    require({f'compatible=zunoos-managed-alpha-{arch}-update'.encode(), b'version=1.3.1', b'format=verity',
             f"sha256={auth_record['rc2_root_sha256']}".encode(), f'size={root.stat().st_size}'.encode(),
             b'filename=rootfs.squashfs'} <= set(manifest), f'{arch} RAUC payload metadata differs')
    pin = (artifacts/'rescue-template-pin.txt').read_text()
    require(re.fullmatch(f"ZUNO_RESCUE_PIN_V1\n{arch} {rescue_record['template_sha256']}\n", pin)
            and rescue_record['readonly'] is True and rescue_record['unsigned_provisioning'] == 'refused',
            f'{arch} unsigned rescue evidence differs from the requested pin')
    return {'authorization': auth_record, 'rescue': rescue_record, 'template_slots': template,
            'construction_bundle_sha256': sha(artifacts/'construction.raucb')}


def instructions(request_sha, packet=PACKET, output=HD2/'managed-alpha-rc2-public-signatures', revision=''):
    return f"""ZunoOS Managed Alpha 1.3.1 QEMU RC2{revision} offline signing

Request SHA-256
{request_sha}

1. Review the two update manifests, two rescue pins and verified results.
2. Disconnect Wi-Fi and Ethernet. Mount your encrypted ZunoOS Keys image
   from Seagate using Finder. Keep custody and passphrases with you.
3. Run this in Terminal while offline.

cd "{packet}" &&
/opt/homebrew/bin/python3 sign-managed-alpha-offline.py --packet . \\
  --custody "/Volumes/ZunoOS Keys/ZunoOS-Alpha" \\
  --enrollment "{ENROLLMENT_PATH}" \\
  --output "{output}" \\
  --expected-request-sha256 {request_sha} \\
  --openssl /opt/homebrew/opt/openssl@3/bin/openssl

4. Type SIGN-ALPHA to confirm. Enter the update leaf and rescue leaf
   passphrases in Terminal when prompted. These are enrollment entries 2 and 4.
5. After the four public CMS files have been saved and read back, eject the
   ZunoOS Keys image and Seagate. Reconnect the Mac and report the public
   signature folder path and the printed SHA-256 digests.
"""


def trusted_enrollment():
    previous = load(PRECEDING)
    expected = previous['enrollment_manifest_sha256']
    require(expected == '189ee654bab36148aa6c57502290cc6ce54235b9250d795d1ad2dd3be06b76f5'
            and sha(ENROLLMENT_PATH) == expected, 'Public enrollment differs from the pinned manifest')
    manifest = ENROLLMENT_PATH.read_text().splitlines()
    pins = {}
    for role in ('update', 'rescue'):
        leaf = ENROLLMENT_PATH.parent/role/'leaf.pem'
        require(manifest.count(f'{sha(leaf)}  {role}/leaf.pem') == 1, f'{role} leaf differs from enrollment')
        der = subprocess.check_output([OPENSSL, 'x509', '-in', str(leaf), '-outform', 'DER'])
        pins[role] = hashlib.sha256(der).hexdigest()
    require(pins == previous['leaf_der_sha256'], 'The RC2 signing roles differ from the verified production packet')
    return expected, pins


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--authorization', type=Path, required=True)
    parser.add_argument('--rescue', type=Path, required=True)
    args = parser.parse_args()
    expected, pins = trusted_enrollment()
    request = {
        'channel': 'managed-alpha', 'purpose': 'managed-alpha-qemu-candidate',
        'enrollment_manifest_sha256': expected, 'leaf_der_sha256': pins,
        'inputs': {}, 'scope': 'Managed Alpha 1.3.1 QEMU RC2 update manifests and rescue pins',
    }
    accepted = {arch: verified(arch, args.authorization, args.rescue) for arch in ARCHES}
    report = """ZunoOS Managed Alpha 1.3.1 QEMU RC2 authorization and signing preparation
24 November 2026

Accounts and sessions
---------------------
x86-64 and ARM64 QEMU booted identical per-architecture Root A payloads to
those staged for RC2. Both denied prelogin admission, refused valid-password
attempts against locked and expired accounts, and refused a duplicate owner.
On both, a deliberately unresponsive compositor failed the required systemd
lock guard and prevented the actual suspend service from starting.

Both guests kept the desktop locked when the configured correct password was
entered during an active guard hold. Release of the guard preserved the same
session owner and generation. Normal PAM unlocking worked afterward. Owner
loss cleared admission, inactive apps and the portal, returned to a protected
greeter, and allowed a new session. The new generation refused stale controls
and portal requests. Both guests completed clean shutdown.

Candidate staging
-----------------
Each RAUC verity manifest binds the exact tested Root A bytes and version 1.3.1.
Both slots of each rescue installation template match those bytes, with
zero-filled unused regions. Each unsealed rescue booted read-only in QEMU,
matched the enrolled rescue and bootstrap certificates, and blocked
provisioning until the new pin receives its authorized signature.

The QA debug shell was enabled only in a disposable test boot partition.
The test-only ARM64 sleep backend and QA credentials are excluded from the
RC2 payloads and signing packet. Full ARM64 suspend and wake remains unverified.
Physical ARM64 remains pending.

Release status
--------------
The two update manifests and two rescue pins are ready for custodian signing.
The positive signed A/B and rescue runs, release-index signature, and final
Alpha admission review remain pending.
"""
    require(not PACKET.exists(), 'RC2 signing packet already exists')
    with tempfile.TemporaryDirectory(prefix='.zuno-rc2-kit-', dir=PACKET.parent) as scratch:
        folder = Path(scratch)/'kit'
        folder.mkdir(mode=0o700)
        for arch in ARCHES:
            for name in ('update-manifest.raucm', 'rescue-template-pin.txt'):
                file = folder/f'{arch}-{name}'
                shutil.copy2(BUILD/arch/name, file)
                request['inputs'][file.name] = sha(file)
            evidence = folder/'evidence'/arch
            evidence.mkdir(parents=True)
            for location, names in (
                (args.authorization/arch, ('authorization.json', 'runtime.json', 'desktop.serial.log',
                                           'guard-held.png', 'greeter.png', 'desktop.png', 'recovered-note.png')),
                (args.rescue/arch, ('unsigned-rescue.json', 'unsigned-rescue.serial.log')),
                (BUILD/arch, ('template-verification.json',)),
            ):
                for name in names:
                    shutil.copy2(location/name, evidence/name)
        shutil.copy2(ROOT/'scripts/sign-managed-alpha-offline.py', folder/'sign-managed-alpha-offline.py')
        (folder/'signing-request.json').write_text(json.dumps(request, indent=2) + '\n')
        request_sha = sha(folder/'signing-request.json')
        (folder/'Offline-Signing-Instructions.txt').write_text(instructions(request_sha))
        (folder/RESULTS).write_text(report)
        (folder/'verified-results.json').write_text(json.dumps({
            'status': 'offline signing ready', 'version': '1.3.1', 'candidate': 'rc2',
            'request_sha256': request_sha, 'architectures': accepted,
            'full_arm64_wake': 'unverified', 'physical_arm64': 'pending', 'alpha_admission': 'pending',
        }, indent=2) + '\n')
        files = sorted(path for path in folder.rglob('*') if path.is_file())
        (folder/'SHA256SUMS').write_text(''.join(f'{sha(path)}  {path.relative_to(folder)}\n' for path in files))
        folder.rename(PACKET)
    subprocess.run(['/usr/bin/shasum', '-a', '256', '-c', 'SHA256SUMS'], cwd=PACKET, check=True)
    (ROOT/'docs'/RESULTS).write_text(report)
    print(f'{request_sha}  {PACKET/"signing-request.json"}')


if __name__ == '__main__':
    main()
