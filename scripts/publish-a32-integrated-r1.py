#!/usr/bin/env python3
"""Publish only A3.2 reports, selected evidence, and reproduction sources."""
import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


HD2 = Path('/Volumes/Macintosh HD2/ZunoOS/releases')
TARGET = HD2 / 'A3.2-integrated-r1'
EVIDENCE = Path('evidence/a3.2-integrated-r1')


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    assert not TARGET.exists()
    results = EVIDENCE / 'verified-results.json'
    assert json.loads(results.read_text())['A3_2_engineering'] == 'verified in QEMU'
    verifier = Path('scripts/verify-a32-integrated-r1.py')
    files = [
        Path('docs/A3.2-Integrated-Results.txt'), Path('docs/Release-Readiness-Checklist.txt'),
        Path('docs/milestones.md'), Path('config/updates/grub.cfg'),
        Path('tests/a32-integrated-r1/operator-checks.sh'),
        Path('scripts/release_readiness.py'), Path('scripts/run-c3-desktop-r2.py'),
        Path('scripts/test_graphics.py'), Path('scripts/test_desktop.py'),
        Path('scripts/audit_graphics.py'), Path('scripts/m110_screenshot.py'),
        Path('scripts/extract-c3-boot-state.py'), verifier, results,
        Path('scripts/prepare-a32-integrated-r1.py'), Path('scripts/run-a32-integrated-r1.py'),
        Path('scripts/audit-a32-installed-r1.py'), Path('scripts/check-a32-schema-refusal-r1.py'),
        Path('scripts/audit-a32-integrated-r1.sh'), Path(__file__).resolve().relative_to(Path.cwd()),
    ]
    inherited = {
        'evidence/c1-r1/verified-results.json': HD2 / 'C1/verified-results.json',
        'evidence/c2-r1/verified-results.json': HD2 / 'C2/evidence/verified-results.json',
        'evidence/c3-desktop-r1/verified-results.json':
            HD2 / 'C3-r3-verified/evidence/c3-desktop-r1/verified-results.json',
        'evidence/c3-r1/schema-r1/verified-results.json':
            HD2 / 'C3-r3-verified/evidence/c3-r1/schema-r1/verified-results.json',
    }
    for arch in ('amd64', 'arm64'):
        source = f'{arch}-corrected-template.json'
        inherited[f'evidence/c2-r1/{source}'] = HD2 / 'C2/evidence' / source
        files.extend(EVIDENCE / f'{arch}-{suffix}' for suffix in (
            'media.json', 'rescue-runtime.json', 'rescue.serial.log', 'installed-slots.json',
            'unknown-schema.json', 'unknown-schema.serial.log', 'unknown-schema-grubenv.txt',
            'post-shutdown-grubenv.txt',
        ))
        files.extend(EVIDENCE / arch / name for name in (
            'runtime.json', 'desktop.serial.log', 'greeter.png', 'desktop.png', 'recovered-note.png',
        ))
    for relative, published in inherited.items():
        assert Path(relative).read_bytes() == published.read_bytes()
        files.append(Path(relative))
    keys = json.loads(Path('config/c2-credentials.local.json').read_text())
    secrets = [value.encode() for row in keys.values() for value in row.values()]
    private_pem = re.compile(rb'(?m)^-----BEGIN (?:[A-Z0-9]+ )*PRIVATE KEY-----')
    with tempfile.TemporaryDirectory(dir=HD2, prefix='.a32-integrated-') as directory:
        staged = Path(directory) / TARGET.name
        manifest = {}
        for path in sorted(set(files)):
            assert not path.is_symlink()
            content = path.read_bytes()
            if path.suffix != '.png':
                assert not private_pem.search(content) and all(secret not in content for secret in secrets)
            destination = staged / path
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, destination)
            manifest[str(path)] = sha(path)
            assert sha(destination) == manifest[str(path)]
        (staged / 'publication-manifest.json').write_text(json.dumps({
            'publication': TARGET.name, 'physical_ARM64': 'pending', 'files': manifest,
        }, indent=2) + '\n')
        staged.rename(TARGET)
    assert all(sha(TARGET / name) == digest for name, digest in manifest.items())
    assert set(manifest) == {str(path.relative_to(TARGET)) for path in TARGET.rglob('*')
                             if path.is_file() and path.name != 'publication-manifest.json'}
    derived = subprocess.check_output([sys.executable, '-B', str(verifier)], cwd=TARGET)
    assert json.loads(derived) == json.loads(results.read_text())
    print(f'A3.2 HD2 publication verified {len(manifest)} files at {TARGET}')


if __name__ == '__main__':
    main()
