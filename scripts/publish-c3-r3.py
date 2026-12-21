#!/usr/bin/env python3
"""Publish the verified C3 evidence to the local Macintosh HD2 volume."""
import hashlib
import json
import shutil
import tempfile
from pathlib import Path

from verify_c3_desktop import verify


ROOT = Path(__file__).resolve().parents[1]
RELEASES = Path('/Volumes/Macintosh HD2/ZunoOS/releases')
TARGET = RELEASES / 'C3-r3-verified'
EVIDENCE = Path('evidence/c3-desktop-r1')


def inventory(root):
    files = {}
    for path in sorted(root.rglob('*')):
        if path.is_symlink():
            raise ValueError(f'Symlink in publication: {path}')
        if path.is_file() and path.name != 'publication-manifest.json':
            files[str(path.relative_to(root))] = hashlib.sha256(path.read_bytes()).hexdigest()
    return files


def publish():
    results = verify()
    saved_results = json.loads((ROOT / EVIDENCE / 'verified-results.json').read_text())
    assert saved_results == {'C3_desktop': 'verified', 'architectures': results}
    assert not TARGET.exists()
    previous = RELEASES / 'C3-r2-partial'
    assert inventory(previous) == json.loads((previous / 'publication-manifest.json').read_text())['files']
    files = [
        Path('docs/C3-results.txt'), Path('docs/Release-Readiness-Checklist.txt'),
        Path('docs/milestones.md'), Path('config/updates/grub.cfg'),
        Path('scripts/run-c3-desktop-r2.py'), Path('scripts/verify_c3_desktop.py'),
        Path('scripts/publish-c3-r3.py'), Path('scripts/m110_screenshot.py'),
        Path('scripts/test_graphics.py'), Path('scripts/test_desktop.py'),
        Path('scripts/audit_graphics.py'),
        Path('scripts/extract-c3-boot-state.py'),
        EVIDENCE / 'rescue-image-audit.json', EVIDENCE / 'verified-results.json',
    ]
    for pattern in ('build-m*-disk.sh', 'build-m*-template.sh'):
        files.extend(path.relative_to(ROOT) for path in (ROOT / 'scripts').glob(pattern))
    for arch in ('amd64', 'arm64'):
        files.append(EVIDENCE / f'{arch}-post-shutdown-grubenv.txt')
        for name in ('runtime.json', 'desktop.serial.log', 'greeter.png', 'desktop.png', 'recovered-note.png'):
            files.append(EVIDENCE / arch / name)
    with tempfile.TemporaryDirectory(prefix='.c3-publish-', dir=RELEASES) as temp:
        staging = Path(temp) / TARGET.name
        shutil.copytree(previous, staging)
        for relative in files:
            target = staging / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(ROOT / relative, target)
            assert target.read_bytes() == (ROOT / relative).read_bytes()
        (staging / 'README.txt').write_text(
            'ZunoOS C3 bounded boot-state recovery qualification\n'
            'Verified in x86-64 and ARM64 QEMU. See docs/C3-results.txt.\n'
            'Physical ARM64 testing remains pending.\n'
        )
        manifest = inventory(staging)
        assert all(Path(name).suffix in {'.txt', '.md', '.py', '.sh', '.json', '.log', '.png', '.cfg'}
                   for name in manifest)
        keys = json.loads((ROOT / 'config/c2-credentials.local.json').read_text())
        for name in manifest:
            if Path(name).suffix != '.png':
                content = (staging / name).read_bytes()
                assert all(value.encode() not in content for row in keys.values() for value in row.values())
        (staging / 'publication-manifest.json').write_text(json.dumps({
            'publication': TARGET.name, 'status': 'verified in QEMU', 'files': manifest,
        }, indent=2) + '\n')
        staging.rename(TARGET)
    assert inventory(TARGET) == json.loads((TARGET / 'publication-manifest.json').read_text())['files']
    print(f'C3 HD2 readback verified {len(manifest)} files at {TARGET}')


if __name__ == '__main__':
    publish()
