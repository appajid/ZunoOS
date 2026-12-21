"""Record exact-media QEMU results and publish a Managed Alpha review candidate."""
import hashlib
import json
from pathlib import Path
import re
import runpy
import shutil

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = ROOT / 'evidence/managed-alpha-1.3.0-qemu-rc1'
PACKAGE = ROOT / 'build/managed-alpha-1.3.0-qemu-rc1-package'
RELEASES = Path('/Volumes/Macintosh HD2/ZunoOS/releases')
TARGET = RELEASES / 'Managed-Alpha-1.3.0-QEMU-RC1'
ID = 'managed-alpha-1-3-0-qemu-rc1'
ARCHES = ('amd64', 'arm64')


def sha(data):
    return hashlib.sha256(data).hexdigest()


def file_sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def write_json(base, name, record):
    with (base / name).open('x') as stream:
        json.dump(record, stream, indent=2)
        stream.write('\n')


def put(base, name, data):
    target = base / name
    target.parent.mkdir(exist_ok=True, parents=True)
    with target.open('xb') as output:
        output.write(data)


def exact_evidence(arch, media):
    base = EVIDENCE / arch
    rec = json.loads((base / 'packaged-rescue.json').read_text())
    desktop = json.loads((base / 'desktop/runtime.json').read_text())
    rescue_log = (base / 'packaged-rescue.serial.log').read_bytes()
    desktop_log = (base / 'desktop/desktop.serial.log').read_bytes()
    assert rec['architecture'] == desktop['architecture'] == arch
    assert rec['read_only_rescue'] and desktop['physical_ARM64'] == rec['physical_arm64'] == 'pending'
    assert sha(rescue_log) == rec['serial_sha256'] and sha(desktop_log) == desktop['serial_sha256']
    assert desktop['rescued_input_sha256'] == rec['fresh_installed_sha256']
    rescue_marks = (
        b'RESCUE_PIN_VERIFIED', b'ALPHA_RESCUE_WRONG_PIN_REFUSED',
        b'M12_INSTALL_PHASE copy_verified', b'ALPHA_PROVISION_EXIT=0',
        b'ALPHA_RESCUE_ENCRYPTED_IMAGE_AND_BOTH_SLOTS_OK', b'ALPHA_PACKAGED_FRESH_INSTALL_EXPORTED',
        b'reboot: Power down',
    )
    desktop_marks = (
        b'GRUB_SELECT slot=A', b'M12_ENCRYPTED_STATE_UNLOCKED', b'HEALTHY slot=A',
        b'GREETER_FRAME', b'AUTH_DENIED', b'LOGIN_ACTIVE', b'DOCUMENT_OPEN bytes=16',
        b'LOCK_MAPPED', b'SESSION_LOGOUT', b'CLEANUP_COMPLETE', b'reboot: Power down',
    )
    assert all(mark in rescue_log for mark in rescue_marks)
    assert all(mark in desktop_log for mark in desktop_marks)
    assert b'HEALTH_FAILED' not in desktop_log
    put(PACKAGE, f'evidence/{arch}-packaged-rescue.serial.log', rescue_log)
    put(PACKAGE, f'evidence/{arch}-desktop.serial.log', desktop_log)
    for name in ('greeter', 'desktop', 'recovered-note'):
        img = (base / 'desktop' / f'{name}.png').read_bytes()
        assert img.startswith(b'\x89PNG\r\n\x1a\n')
        put(PACKAGE, f'evidence/{arch}-{name}.png', img)
    return {
        'rescue': rec, 'desktop': desktop,
        'signed_rescue_sha256': media[rec['packaged_rescue']]['sha256'],
        'signed_update_sha256': media[f'media/{arch}/managed-alpha-update.raucb']['sha256'],
    }


def main():
    assert not TARGET.exists()
    media = json.loads((EVIDENCE / 'media-readback.json').read_text())
    assert len(media) == 4 and all((PACKAGE / p).stat().st_size == r['bytes'] for p, r in media.items())
    candidate = {'candidate_id': ID, 'scope': 'internal native desktop in QEMU',
                 'physical_arm64': 'pending', 'media': media, 'architectures': {}}
    for arch in ARCHES:
        candidate['architectures'][arch] = exact_evidence(arch, media)
    candidate['carried_forward_signed_ab_evidence_sha256'] = file_sha(
        RELEASES / 'A3.3-managed-alpha-signed-r1/verification.json')
    candidate['production_backup_evidence_sha256'] = file_sha(
        RELEASES / 'A3.3-production-backup-verified-r1/verification.json')
    write_json(PACKAGE, 'evidence/exact-candidate-qemu.json', candidate)
    for name in ('run-managed-alpha-package-qa.py', 'verify-managed-alpha-release.py',
                 'release_readiness.py', 'prepare-managed-alpha-package-qa.sh'):
        put(PACKAGE, f'docs/{name}', (ROOT / 'scripts' / name).read_bytes())
    put(PACKAGE, 'evidence/package-prep.serial.log', (EVIDENCE / 'package-prep.serial.log').read_bytes())
    put(PACKAGE, 'docs/Managed-Alpha-Readiness-Results.txt',
        (ROOT / 'docs/Managed-Alpha-Readiness-Results.txt').read_bytes())

    checks = {
        'baseline': ('passed', 'Fresh exact rescue provision and graphical desktop checks on both architectures.'),
        'accounts-session': ('bounded', 'Fresh account creation, login refusal and logout cleanup pass. Lock-before-sleep and broader authorization remain open.'),
        'trust-updates': ('bounded', 'Signed A/B and independent rescue qualify the unchanged media. Detached distribution index signing and managed policy review remain open.'),
        'install-recovery': ('bounded', 'Fresh rescue and encrypted installation pass. Exact-candidate interrupted-write and failed-boot recovery matrix remains open.'),
        'desktop-accessibility': ('bounded', 'Graphical persistence and session tests pass. Accessibility, display scaling, hotplug and IME remain open.'),
        'resources-reliability': ('bounded', 'Boot and desktop health pass with 1 GiB assigned. Comparable pressure and longer soak/boot checks remain open.'),
        'compatibility-scope': ('passed', 'This candidate is scoped to native QEMU desktop. The enumerated roots contain no Wine packages.'),
        'supply-chain': ('bounded', 'Installed packages and asset paths inventoried. Source delivery, reproducibility and license/asset redistribution review remain open.'),
        'operator-guidance': ('bounded', 'Virtual provisioning and verification guide supplied. Full recovery, upgrade and external operator validation remain open.'),
        'physical-amd64': ('pending', 'Current ThinkPad hardware testing is outside this QEMU run.'),
        'physical-arm64': ('pending', 'Physical ARM64 testing remains pending.'),
        'alpha-feedback': ('pending', 'Tester soak and feedback follow admission.'),
    }
    checklist = {'schema': 1, 'candidate_id': ID, 'track': 'qemu-alpha',
                 'architectures': list(ARCHES), 'gates': []}
    for name, (status, notes) in checks.items():
        gate = {'id': name, 'status': status, 'notes': notes}
        if status == 'passed':
            path = f'proof-{name}.json'
            source = 'evidence/exact-candidate-qemu.json' if name == 'baseline' else 'inventory/source-inventory.json'
            write_json(PACKAGE / 'evidence', path, {
                'candidate_id': ID, 'gate': name, 'result': 'verified', 'architectures': list(ARCHES),
                'synthetic': False, 'source': source, 'source_sha256': file_sha(PACKAGE / source),
            })
            gate['proof'] = {'path': path, 'sha256': file_sha(PACKAGE / 'evidence' / path)}
        checklist['gates'].append(gate)
    write_json(PACKAGE / 'evidence', 'admission-checklist.json', checklist)
    checker = runpy.run_path(str(ROOT / 'scripts/release_readiness.py'))
    admission = checker['evaluate'](checklist, PACKAGE / 'evidence', 'qemu-alpha', ID)
    assert admission['admission'] == 'blocked'
    write_json(PACKAGE / 'evidence', 'admission-result.json', admission)

    enrolment = json.loads((RELEASES / 'A3.3-alpha-production-enrollment-r1/enrollment-record.json').read_text())
    index = {
        'schema': 1, 'candidate': ID, 'version': '1.3.0', 'channel': 'managed-alpha', 'track': 'qemu-alpha',
        'enrollment_sha256': enrolment['custodian_supplied_manifest_sha256'],
        'source_inventory_sha256': file_sha(PACKAGE / 'inventory/source-inventory.json'), 'artifacts': [],
    }
    for path in sorted(PACKAGE.rglob('*')):
        if path.is_dir():
            continue
        name = str(path.relative_to(PACKAGE))
        assert re.fullmatch(r'[a-zA-Z0-9_./-]+', name)
        if name in media:
            arch = name.split('/')[1]
            kind = 'rescue-image' if name.endswith('.img') else 'rauc-verity-update'
            row = media[name]
        else:
            arch, kind = 'all', 'support'
            row = {'bytes': path.stat().st_size, 'sha256': file_sha(path)}
        index['artifacts'].append({'path': name, 'arch': arch, 'kind': kind, **row})
    assert 4 <= len(index['artifacts']) <= 96
    write_json(PACKAGE, 'release-index.json', index)
    hashes = {row['path']: row['sha256'] for row in index['artifacts']}
    hashes['release-index.json'] = file_sha(PACKAGE / 'release-index.json')
    put(PACKAGE, 'SHA256SUMS', ''.join(f'{value}  {path}\n' for path, value in sorted(hashes.items())).encode())
    PACKAGE.rename(TARGET)
    assert {str(p.relative_to(TARGET)) for p in TARGET.rglob('*') if p.is_file()} == {
        *hashes, 'SHA256SUMS',
    }
    for path, expected in hashes.items():
        assert file_sha(TARGET / path) == expected, path
    print(json.dumps(admission, indent=2))
    print(f'Read-back verified {len(hashes) + 1} files at {TARGET}.')


if __name__ == '__main__':
    main()
