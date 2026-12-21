"""Publish the verified CA replacement evidence and public authorization fixtures."""
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

from verify_ca_replacement import ROOT, verify


HD2 = Path('/Volumes/Macintosh HD2/ZunoOS/releases')
TARGET = HD2 / 'A3.3-ca-replacement-r1'
BUILD = Path('build/a33-ca-replacement-r1')
SOURCES = (
    'docs/A3.3-CA-Replacement-Results.txt', 'docs/Release-Readiness-Checklist.txt', 'docs/milestones.md',
    'trust/main.cpp', 'rescue/verify-replacement-media.sh', 'rescue/provision-verified.sh',
    'tests/ca-replacement-agent.sh', 'scripts/create-ca-replacement-keys.py',
    'scripts/build-ca-replacement.sh', 'scripts/prepare-ca-replacement.py',
    'scripts/patch-ca-replacement-rescue.sh', 'scripts/patch-ca-rescue-template.py',
    'scripts/sign-ca-replacement.py', 'scripts/run-ca-replacement.py', 'scripts/audit-ca-replacement.py',
    'scripts/audit-ca-replacement-boot-state.sh', 'scripts/audit-ca-replacement-authorities.py',
    'scripts/verify_ca_replacement.py', 'scripts/publish-ca-replacement.py',
)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


result = verify()
verified = ROOT / 'verified-results.json'
assert json.loads(verified.read_text()) == result and not TARGET.exists()
paths = {Path(name): Path(name) for name in SOURCES}
paths[verified] = verified
authorities = ROOT / 'public-authorities.json'
paths[authorities] = authorities
for arch, row in result['architectures'].items():
    for suffix in ('slots.json', 'rescue.json', 'update-signing.json', 'rescue-signing.json',
                   'rescue-template-audit.json', 'stopped-audit.json', 'stopped-grubenv.txt', 'build.log',
                   'template-build.log'):
        path = ROOT / f'{arch}-{suffix}'
        paths[path] = path
    for name in (*row['slots']['logs'], *row['rescue']['logs']):
        path = ROOT / name
        paths[path] = path
    for policy, evidence in (('authorizations', 'update_signing'), ('pins', 'rescue_signing')):
        for name, expected in row[evidence]['approvals'].items():
            relative = Path(arch) / policy / name
            assert digest(BUILD / relative) == expected
            paths[Path('public') / relative] = BUILD / relative
for role, pins in result['public_authorities']['roles'].items():
    for name in ('ca', 'crl'):
        relative = Path('public') / role / f'{name}.pem'
        assert digest(BUILD / relative) == pins[f'{name}_sha256']
        paths[relative] = BUILD / relative

credentials = json.loads(Path('config/c2-credentials.local.json').read_text())
secrets = [value.encode() for row in credentials.values() for value in row.values()]
private_pem = re.compile(rb'(?m)^-----BEGIN (?:[A-Z0-9]+ )*PRIVATE KEY-----')
with tempfile.TemporaryDirectory(prefix='.ca-replacement-', dir=HD2) as temporary:
    stage = Path(temporary) / TARGET.name
    manifest = {}
    for relative, source in sorted(paths.items()):
        data = source.read_bytes()
        assert relative.suffix in {'.py', '.sh', '.cpp', '.txt', '.md', '.json', '.log', '.cms', '.pem'}
        assert not private_pem.search(data) and all(secret not in data for secret in secrets)
        path = stage / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, path)
        manifest[str(relative)] = hashlib.sha256(data).hexdigest()
        assert digest(path) == manifest[str(relative)]
    (stage / 'publication-manifest.json').write_text(json.dumps({
        'publication': TARGET.name, 'physical_ARM64': 'pending', 'files': manifest,
    }, indent=2) + '\n')
    stage.rename(TARGET)
assert all(digest(TARGET / name) == expected for name, expected in manifest.items())
assert set(manifest) == {str(path.relative_to(TARGET)) for path in TARGET.rglob('*')
                         if path.is_file() and path.name != 'publication-manifest.json'}
reproduced = subprocess.check_output([sys.executable, '-B', 'scripts/verify_ca_replacement.py'], cwd=TARGET)
assert json.loads(reproduced) == result
print(f'CA replacement HD2 publication verified {len(manifest)} files at {TARGET}')
