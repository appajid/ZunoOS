#!/usr/bin/env python3
"""Validate and save the RC2 signed-media QEMU evidence on Macintosh HD2."""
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
KIT = HD2/'releases/Managed-Alpha-1.3.1-QEMU-RC2-Offline-Signing'
DEST = HD2/'releases/Managed-Alpha-1.3.1-QEMU-RC2-Signed-Verified'
REPORT = 'Managed-Alpha-RC2-Signed-QEMU-Results.txt'
REQUEST = '72bdaa93eea656fa7bc9a8f7927175c5be6ed99589581d17887ee39d86c4b050'
SIGNATURES = {
    'amd64-rescue.cms': '5e52d89ea938f5539debe1b2fa49de23a578cca1e979be5425bc43bca06a2a45',
    'amd64-update.cms': '6b8faf2f720758a7e9a719bccb91efe92fbbff2d26d370f5b9bb390c22c5d8dc',
    'arm64-rescue.cms': '8c879713a495a365aa013bba3ad9e5d224dc47543f67291f5024cb3eef6b48d9',
    'arm64-update.cms': '263cee4e71138f3afeaf7d50ca84560adfbf519adda47f8dfe7a0202e0696ede',
}
R2_REQUEST = 'aaff109a321c5b63c5e70e9c04c13f402ae34001ad7e9d70fa9b025ca458796b'
R2_SIGNATURES = {
    'amd64-rescue.cms': '6a361e4d6dc207f5de3ca2f0ada94784573d78fbbe4cfb0998cb35d9c6812472',
    'amd64-update.cms': '4af1bb26aa068380090186a530911b5e83b0b9a9541764b8312db853ddbfa96b',
    'arm64-rescue.cms': '492f5e58f97fe66bb1f5f768b8a2111460fd568a7e65783b9742309ecd40c891',
    'arm64-update.cms': 'e638dfe62fdabfecb151897e7ce8aa1b168d3ba2f9e37d9087db387e80738b5e',
}


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def file_sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def load(path):
    return json.loads(path.read_bytes())


def signature_trailer(path):
    with path.open('rb') as stream:
        stream.seek(-8, 2)
        length = int.from_bytes(stream.read(8), 'big')
        require(0 < length <= 65536, 'Unexpected CMS trailer size')
        stream.seek(-8-length, 2)
        return stream.read(length)


def check_logs(base, arch, req, qualified, revision, expected_sigs):
    stage = base/arch
    distro = BUILD.with_name(f'managed-alpha-rc2-{revision}')/arch
    updates = load(stage/'updates/verified.json')
    rescue = load(stage/'rescue/verified.json')
    proof = qualified['architectures'][arch]
    root_record = {'r1':'authorization','r2':'ordinary_boot','r3':'desktop'}[revision]
    expected_root = proof[root_record]['rc2_root_sha256' if revision == 'r1' else 'root_sha256']
    require(updates['architecture'] == rescue['architecture'] == arch
            and updates['physical_arm64'] == rescue['physical_arm64'] == 'pending', f'{arch} test identity')
    require(updates['manifest_sha256'] == req['inputs'][f'{arch}-update-manifest.raucm']
            and rescue['signed_pin_sha256'] == req['inputs'][f'{arch}-rescue-template-pin.txt']
            and updates['root_sha256'] == expected_root,
            f'{arch} RC2 input identity')
    require([(row['booted_slot'], row['updated_slot']) for row in updates['steps']]
            == [('A', 'B'), ('B', 'A'), ('A', None)], f'{arch} update path')
    artifacts = []
    versions = []
    logs = []
    for number, row in enumerate(updates['steps'], 1):
        slot, target = row['booted_slot'], row['updated_slot']
        name = f'{number}-{slot}-to-{target}.serial.log' if target else f'{number}-cold-{slot}.serial.log'
        require(row['log'] == name, f'{arch} unexpected log path')
        log = stage/'updates'/name
        trace = log.read_bytes()
        require(sha(trace) == row['serial_sha256'], f'{arch} update serial checksum')
        match = re.search(f'ZUNO_M9 HEALTHY slot={slot} version=([^ ]+) '.encode(), trace)
        require(match is not None, f'{arch} missing cold slot health')
        versions.append(match.group(1).decode('ascii'))
        markers = [f'ZUNO_M9 GRUB_SELECT slot={slot}'.encode(), b'RC2_ACTIVE_SLOT_AND_SAVED_NOTE_OK',
                   b'reboot: Power down']
        if target:
            markers += [b'RC2_STAGE_EXIT=0', b'RC2_INSTALLED_SLOT_READBACK_OK',
                        b'INSTALL_WORKER_COMPLETE verified_exit=0',
                        f'ZUNO_TRUST VERIFIED manifest_sha256={updates["manifest_sha256"]} payload_verity=1'.encode()]
        else:
            markers += [b'RC2_BOTH_SLOTS_HEALTHY_READBACK_OK']
        require(all(marker in trace for marker in markers), f'{arch} {name} checkpoint missing')
        logs.append(log)
    rescue_log = stage/'rescue/signed-rescue.serial.log'
    trace = rescue_log.read_bytes()
    require(sha(trace) == rescue['serial_sha256'] and rescue['read_only_rescue']
            and rescue['recovery_key_accepted'], f'{arch} rescue evidence identity')
    markers = (b'ZUNO_TRUST RESCUE_PIN_VERIFIED', b'ALPHA_RESCUE_WRONG_PIN_REFUSED',
               b'ALPHA_PROVISION_EXIT=0', b'ALPHA_RESCUE_ENCRYPTED_IMAGE_AND_BOTH_SLOTS_OK',
               b'RC2_RECOVERY_KEY_ACCEPTED', b'reboot: Power down')
    require(all(marker in trace for marker in markers), f'{arch} rescue checkpoints missing')
    if revision in ('r2', 'r3'):
        first_version = '1.3.1' if revision == 'r3' else '1.3.0'
        require(updates['revision'] == rescue['revision'] == revision
                and versions == [first_version, '1.3.1', '1.3.1']
                and rescue['installed_slot_version'] == '1.3.1'
                and b'RC2_INSTALLED_RESCUE_SLOT_4_VERSION=1.3.1' in trace
                and b'RC2_INSTALLED_RESCUE_SLOT_5_VERSION=1.3.1' in trace,
                f'{arch} installed version did not qualify')
    logs.extend([rescue_log, stage/'updates/verified.json', stage/'rescue/verified.json'])
    bundle = distro/'fixtures/managed-alpha.raucb'
    media = distro/'managed-rescue.img'
    for path, expected in ((bundle, updates['signed_bundle_sha256']), (media, rescue['signed_rescue_sha256'])):
        require(path.is_file() and not path.is_symlink() and re.fullmatch(r'[0-9a-f]{64}', expected),
                f'{arch} invalid media identity')
        artifacts.append({'path': str(path), 'bytes': path.stat().st_size, 'sha256': expected})
    proofs = {
        f'{arch}-update.cms': signature_trailer(bundle),
        f'{arch}-rescue.cms': (distro/'rescue-template-pin.cms').read_bytes(),
    }
    for name, content in proofs.items():
        require(sha(content) == expected_sigs[name], f'{name} differs from the custodian’s public signature')
    return {'updates': updates, 'rescue': rescue, 'boot_version_labels': versions,
            'artifacts': artifacts}, logs, proofs


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--evidence', type=Path, required=True)
    parser.add_argument('--revision', choices=('r1', 'r2'), default='r1')
    args = parser.parse_args()
    second = args.revision == 'r2'
    kit = KIT.with_name(KIT.name.replace('-Offline-', '-R2-Offline-')) if second else KIT
    destination = DEST.with_name(DEST.name.replace('-Signed-', '-R2-Signed-')) if second else DEST
    report_file = REPORT.replace('-Signed-', '-R2-Signed-') if second else REPORT
    request = R2_REQUEST if second else REQUEST
    expected_sigs = R2_SIGNATURES if second else SIGNATURES
    require(file_sha(kit/'signing-request.json') == request, 'Unexpected RC2 signing request')
    req = load(kit/'signing-request.json')
    qualified = load(kit/'verified-results.json')
    require(qualified['request_sha256'] == request, 'Unexpected RC2 qualification record')
    results = {}
    copied = []
    signatures = {}
    for arch in ('amd64', 'arm64'):
        result, logs, proofs = check_logs(args.evidence, arch, req, qualified, args.revision, expected_sigs)
        results[arch] = result
        copied.extend(logs)
        signatures.update(proofs)
    mismatches = {arch: row['boot_version_labels'][1:] for arch, row in results.items()
                  if row['boot_version_labels'][1:] != ['1.3.1', '1.3.1']}
    label_detail = ''
    if mismatches:
        lines = ['The signed RAUC manifests identify version 1.3.1. The RC2 root']
        lines += [f'boot health labels for {arch} were {" and ".join(versions)} on B and A.'
                  for arch, versions in mismatches.items()]
        lines += ['Slot read-back hashes identify the installed bytes as RC2.',
                  'This version discrepancy remains open for release admission.']
        label_detail = '\n'.join(lines) + '\n\n'
    if second:
        label_detail = ('Both cold-booted RC2 slots and both newly provisioned rescue slots\n'
                        'reported 1.3.1 on each architecture.\n\n')
    retry_log = args.evidence/'arm64-rescue-initial-inspection.serial.log'
    retry_note = ''
    if second and retry_log.is_file():
        require(b"Can't lookup blockdev" in retry_log.read_bytes(), 'Unexpected initial ARM64 rescue trace')
        copied.append(retry_log)
        retry_note = ('The initial ARM64 rescue inspection lost its loop partition after\n'
                      'provisioning. The rerun read the version from the same read-only\n'
                      'partition mappings used for the hash checks and passed.\n\n')
    title = 'RC2 revision 2' if second else 'RC2'
    dates = '25 November 2026' if second else '24–25 November 2026'
    report = f"""ZunoOS Managed Alpha {title} signed A/B updates and rescue
{dates}

Production signatures
---------------------
All four public CMS signatures matched the independently supplied RC2
digests. The host verified the enrolled production certificate chains
and CRLs and the exact approved update manifests and rescue pins.

Signed A/B updates
-------------------
x86-64 and ARM64 QEMU booted the RC1 A slot and authenticated the signed
RC2 verity bundle for the actual A-to-B install. Each booted and confirmed
RC2 B, installed the same signed bundle back onto A, then cold-booted and
confirmed RC2 A. Each written root matched the RC2 fingerprint, both
slots were healthy with no trials pending, and the saved note was
preserved across all three boots. Both updated roots contained the
lock-before-suspend guard.

Signed rescue
-------------
Both signed rescue images booted read-only. Each authenticated the
rescue pin, rejected an incorrect requested pin, provisioned a fresh
LUKS-encrypted installation, and verified the RC2 root bytes in both
slots. A separate cryptsetup test accepted the new recovery key. The
rescue and update workflows shut down cleanly. QEMU used 1 GiB per guest.

{retry_note}Release status
--------------
{label_detail}The signed media remain on Macintosh HD2 at the paths and SHA-256
fingerprints in verified-results.json. The results archive contains the
public proofs and serial evidence. The release index and final Alpha
admission review remain pending. Physical ARM64 testing remains pending.
"""
    with tempfile.TemporaryDirectory(prefix='.zuno-rc2-signed-', dir=destination.parent) as temporary:
        stage = Path(temporary)/'results'
        stage.mkdir()
        for file in copied:
            target = stage/'evidence'/file.relative_to(args.evidence)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(file, target)
            require(file_sha(file) == file_sha(target), f'Read-back mismatch for {file.name}')
        (stage/'public-signatures').mkdir()
        for name, content in signatures.items():
            (stage/'public-signatures'/name).write_bytes(content)
        for name in req['inputs'].keys() | {'signing-request.json'}:
            shutil.copy2(kit/name, stage/name)
        (stage/report_file).write_text(report)
        result = {
            'status': 'signed A/B and rescue verified in QEMU', 'release_index': 'pending',
            'alpha_admission': 'pending', 'physical_arm64': 'pending', 'candidate': 'rc2',
            'revision': args.revision, 'request_sha256': request, 'signatures': expected_sigs,
            'architectures': results,
            'version_label_discrepancies': mismatches,
            'release_blockers_found': ['runtime-version-label'] if mismatches else [],
        }
        (stage/'verified-results.json').write_text(json.dumps(result, indent=2) + '\n')
        files = sorted(path for path in stage.rglob('*') if path.is_file())
        (stage/'SHA256SUMS').write_text(''.join(f'{file_sha(path)}  {path.relative_to(stage)}\n' for path in files))
        require(not destination.exists(), 'RC2 verification package already exists')
        stage.rename(destination)
    subprocess.run(['/usr/bin/shasum', '-a', '256', '-c', 'SHA256SUMS'], cwd=destination, check=True)
    (ROOT/'docs'/report_file).write_text(report)
    print(destination)


if __name__ == '__main__':
    main()
