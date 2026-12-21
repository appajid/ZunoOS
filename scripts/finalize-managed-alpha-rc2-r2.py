"""Freeze the HD2 review package from the verified RC2 revision 2 artifacts."""
import json
from pathlib import Path
import re
import runpy
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
RELEASES = Path('/Volumes/Macintosh HD2/ZunoOS/releases')
NAME = 'Managed-Alpha-1.3.1-QEMU-RC2-R2'
CANDIDATE = 'managed-alpha-1-3-1-qemu-rc2-r2'
ENROLLMENT = '189ee654bab36148aa6c57502290cc6ce54235b9250d795d1ad2dd3be06b76f5'
MEDIA_REQUEST = 'aaff109a321c5b63c5e70e9c04c13f402ae34001ad7e9d70fa9b025ca458796b'
ARCHES = ('amd64', 'arm64')
COMMON = runpy.run_path(str(ROOT / 'scripts/finalize-managed-alpha-qemu-package.py'))
file_sha, put, write_json = (COMMON[key] for key in ('file_sha', 'put', 'write_json'))


def copy_evidence(stage, signed, corrected):
    for line in (signed / 'SHA256SUMS').read_text().splitlines():
        fingerprint, name = line.split('  ', 1)
        assert re.fullmatch(r'[A-Za-z0-9_./-]+', name) and '..' not in Path(name).parts
        source = signed / name
        assert source.resolve().is_relative_to(signed.resolve()) and file_sha(source) == fingerprint, name
        put(stage, f'evidence/signed-media/{name}', source.read_bytes())
    put(stage, 'evidence/signed-media/SHA256SUMS', (signed / 'SHA256SUMS').read_bytes())
    put(stage, 'evidence/version/verified-results.json', (corrected / 'verified-results.json').read_bytes())
    put(stage, 'docs/Managed-Alpha-RC2-Version-Correction-Results.txt',
        (corrected / 'Managed-Alpha-RC2-Version-Correction-Results.txt').read_bytes())


def installed_packages(path):
    rows = []
    for section in path.read_text().split('\n\n'):
        fields = dict(line.split(': ', 1) for line in section.splitlines()
                      if ': ' in line and not line[0].isspace())
        if fields.get('Status') == 'install ok installed':
            name = fields['Package']
            rows.append((name, fields['Version'], fields['Architecture'], fields.get('Source', name)))
    assert rows and not any('wine' in row[0] for row in rows), path
    return sorted(rows)


def archive_architecture(stage, arch, signed, corrected):
    updates, rescue = signed['updates'], signed['rescue']
    assert signed['boot_version_labels'] == ['1.3.0', '1.3.1', '1.3.1']
    assert rescue['installed_slot_version'] == '1.3.1'
    assert rescue['read_only_rescue'] and rescue['recovery_key_accepted']
    assert [(s['booted_slot'], s['updated_slot']) for s in updates['steps']] == [
        ('A', 'B'), ('B', 'A'), ('A', None),
    ]
    version = corrected / 'evidence' / arch
    boot = json.loads((version / 'version.json').read_text())
    assert boot['ordinary_boot'] and boot['runtime_version'] == '1.3.1'
    assert boot['architecture'] == arch and boot['root_sha256'] == updates['root_sha256']
    assert file_sha(version / 'desktop.serial.log') == boot['serial_sha256']
    assert file_sha(version / 'system.png') == boot['system_screenshot_sha256']
    for name in ('version.json', 'desktop.serial.log', 'system.png', 'changed-root-files.txt'):
        put(stage, f'evidence/version/{arch}/{name}', (version / name).read_bytes())

    inventory = RELEASES / '.zuno-rc2-r2-package-inventory' / arch
    root = (inventory / 'root.sha256').read_text().strip()
    assert root == updates['root_sha256']
    rows = installed_packages(inventory / 'dpkg-status')
    table = 'package\tversion\tarchitecture\tsource\n' + ''.join('\t'.join(row) + '\n' for row in rows)
    put(stage, f'inventory/{arch}-packages.tsv', table.encode())
    for name in ('copyright-paths.txt', 'zunoos-asset-paths.txt'):
        put(stage, f'inventory/{arch}-{name}', (inventory / name).read_bytes())
    media = {}
    source_base = RELEASES.parent / 'build/managed-alpha-rc2-r2' / arch
    for row, (suffix, name, role, expected) in zip(signed['artifacts'], (
        ('fixtures/managed-alpha.raucb', 'managed-alpha-update.raucb',
         'rauc-verity-update', updates['signed_bundle_sha256']),
        ('managed-rescue.img', 'managed-alpha-rescue.img', 'rescue-image', rescue['signed_rescue_sha256']),
    ), strict=True):
        source = source_base / suffix
        assert str(source) == row['path'] and not source.is_symlink()
        assert row['sha256'] == expected and source.stat().st_size == row['bytes']
        relative = f'media/{arch}/{name}'
        target = stage / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(['/bin/cp', '-c', str(source), str(target)], check=True)
        assert target.stat().st_size == row['bytes']
        media[relative] = {'arch': arch, 'kind': role, 'bytes': row['bytes'], 'sha256': expected}
    return media, {'root_sha256': root, 'installed_packages': len(rows), 'wine_packages': 0}


def admission(stage):
    previous = RELEASES / 'Managed-Alpha-1.3.0-QEMU-RC1/evidence/admission-checklist.json'
    checklist = json.loads(previous.read_text())
    checklist['candidate_id'] = CANDIDATE
    updates = {
        'baseline': 'Signed A/B and fresh rescue passed in QEMU on both architectures. The identical updated root booted the graphical desktop and displayed 1.3.1.',
        'accounts-session': 'RC2 introduces lock-before-suspend. A full candidate-specific authorization regression remains open.',
        'trust-updates': 'Production-signed A/B and rescue passed. Detached release index and managed policy review are pending.',
        'compatibility-scope': 'Native desktop in QEMU. Both exact roots contain no Wine packages.',
        'operator-guidance': 'Virtual provisioning and authentication guide supplied. External operator validation remains open.',
    }
    sources = {'baseline': 'evidence/signed-media/verified-results.json',
               'compatibility-scope': 'inventory/source-inventory.json'}
    for gate in checklist['gates']:
        name = gate['id']
        if name in updates:
            gate['notes'] = updates[name]
        if name in sources:
            source = sources[name]
            path = f'proof-{name}.json'
            write_json(stage / 'evidence', path, {
                'candidate_id': CANDIDATE, 'gate': name, 'result': 'verified',
                'architectures': list(ARCHES), 'synthetic': False, 'source': source,
                'source_sha256': file_sha(stage / source),
            })
            gate['proof'] = {'path': path, 'sha256': file_sha(stage / 'evidence' / path)}
    write_json(stage, 'evidence/admission-checklist.json', checklist)
    evaluate = runpy.run_path(str(ROOT / 'scripts/release_readiness.py'))['evaluate']
    result = evaluate(checklist, stage / 'evidence', 'qemu-alpha', CANDIDATE)
    assert result['admission'] == 'blocked'
    write_json(stage, 'evidence/admission-result.json', result)


def freeze(stage):
    signed = RELEASES / f'{NAME}-Signed-Verified'
    corrected = RELEASES / f'{NAME}-Offline-Signing'
    record = json.loads((signed / 'verified-results.json').read_text())
    correction = json.loads((corrected / 'verified-results.json').read_text())
    assert record['revision'] == 'r2' and record['request_sha256'] == correction['request_sha256'] == MEDIA_REQUEST
    assert file_sha(signed / 'signing-request.json') == MEDIA_REQUEST
    assert file_sha(RELEASES / 'A3.3-alpha-production-enrollment-r1/public-enrollment/enrollment.txt') == ENROLLMENT
    assert record['physical_arm64'] == correction['physical_arm64'] == 'pending'
    copy_evidence(stage, signed, corrected)
    media, systems = {}, {}
    for arch in ARCHES:
        files, system = archive_architecture(stage, arch, record['architectures'][arch], corrected)
        media.update(files)
        systems[arch] = {**system, 'compressed_root_bytes': correction['architectures'][arch]['compressed_root_bytes']}
    write_json(stage, 'inventory/source-inventory.json', {
        'schema': 1, 'candidate': CANDIDATE, 'architectures': systems,
        'media_signing_request_sha256': MEDIA_REQUEST,
        'scope': 'Exact installed package, copyright path and ZunoOS asset inventories from signed root images. '
                 'Source delivery, reproducibility and redistribution review remain open.',
    })
    put(stage, 'evidence/package-inventory.serial.log',
        (ROOT / 'evidence/managed-alpha-rc2-r2-package-inventory.log').read_bytes())
    for name in ('verify-managed-alpha-release.py', 'release_readiness.py'):
        put(stage, f'docs/{name}', (ROOT / 'scripts' / name).read_bytes())
    guide = (ROOT / 'docs/Managed-Alpha-QEMU-Operator-Guide.txt').read_text()
    guide = guide.replace('1.3.0 QEMU candidate', '1.3.1 QEMU RC2 revision 2').replace('24 November', '25 November')
    guide = guide.replace('The package status report records whether that signature is present.',
                          'The detached index signature is pending. Evidence and admission status are in evidence/.')
    put(stage, 'docs/Managed-Alpha-QEMU-Operator-Guide.txt', guide.encode())
    admission(stage)
    index = {
        'schema': 1, 'candidate': CANDIDATE, 'version': '1.3.1', 'channel': 'managed-alpha', 'track': 'qemu-alpha',
        'enrollment_sha256': ENROLLMENT,
        'source_inventory_sha256': file_sha(stage / 'inventory/source-inventory.json'), 'artifacts': [],
    }
    for path in sorted(stage.rglob('*')):
        if path.is_file():
            name = path.relative_to(stage).as_posix()
            assert not path.is_symlink() and re.fullmatch(r'[A-Za-z0-9_./-]+', name)
            metadata = media.get(name)
            if metadata is None:
                metadata = {'arch': 'all', 'kind': 'support', 'bytes': path.stat().st_size, 'sha256': file_sha(path)}
            assert 0 < metadata['bytes'] <= 8 * 1024**3, name
            index['artifacts'].append({'path': name, **metadata})
    assert 4 <= len(index['artifacts']) <= 96
    write_json(stage, 'release-index.json', index)
    hashes = {row['path']: row['sha256'] for row in index['artifacts']}
    hashes['release-index.json'] = file_sha(stage / 'release-index.json')
    put(stage, 'SHA256SUMS', ''.join(f'{value}  {path}\n' for path, value in sorted(hashes.items())).encode())
    return hashes['release-index.json']


def main():
    target = RELEASES / NAME
    assert RELEASES.is_dir() and not target.exists()
    with tempfile.TemporaryDirectory(prefix='.rc2-r2-package-', dir=RELEASES) as temp:
        stage = Path(temp) / NAME
        stage.mkdir()
        digest = freeze(stage)
        assert not target.exists()
        stage.rename(target)
    assert file_sha(target / 'release-index.json') == digest
    print(f'{digest}  {target}/release-index.json')


if __name__ == '__main__':
    main()
