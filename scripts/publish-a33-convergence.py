"""Save verified A3.3 convergence evidence to Macintosh HD2."""
import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from verify_a33_convergence import EVIDENCE, verify


HD2 = Path('/Volumes/Macintosh HD2/ZunoOS/releases')
TARGET = HD2 / 'A3.3-convergence-r1'
BUILD = Path('build/a33-convergence-r1')
sources = [
    'docs/A3.3-Convergence-Results.txt', 'docs/milestones.md', 'docs/Release-Readiness-Checklist.txt',
    'trust/main.cpp', 'rescue/provision-verified.sh', 'tests/a33-convergence-agent.sh',
    'scripts/create-a33-convergence-keys.py', 'scripts/build-a33-convergence.sh',
    'scripts/sign-a33-convergence.py', 'scripts/prepare-a33-convergence.py',
    'scripts/patch-a33-rescue.sh', 'scripts/run-a33-convergence.py',
    'scripts/audit-a33-convergence.py', 'scripts/audit-a33-key-policy.py',
    'scripts/audit-a33-boot-state.sh',
    'scripts/verify_a33_convergence.py',
    'scripts/publish-a33-convergence.py',
]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


results = verify()
expected = EVIDENCE / 'verified-results.json'
assert json.loads(expected.read_text()) == results and not TARGET.exists()
files = {Path(name): Path(name) for name in sources}
files[expected] = expected
key_audit = EVIDENCE / 'key-policy-audit.json'
files[key_audit] = key_audit
for arch, row in results['architectures'].items():
    for name in ('slots', 'rescue', 'rescue-gate', 'stopped-audit', 'signatures'):
        path = EVIDENCE / f'{arch}-{name}.json'
        files[path] = path
    boot_state = EVIDENCE / f'{arch}-stopped-grubenv.txt'
    files[boot_state] = boot_state
    for log in (*row['slots']['logs'], *row['rescue_gate']['logs'],
                *(n for p in row['rescue']['policies'].values() for n in p['logs'])):
        path = EVIDENCE / log
        files[path] = path
    for signature in sorted((BUILD / arch / 'rescue-signatures').glob('*.cms')):
        relative = signature.relative_to(BUILD)
        assert sha(signature) == row['signing']['files'][str(relative.relative_to(arch))]
        files[Path('public') / relative] = signature
for role in ('update', 'rescue'):
    for phase in ('overlap', 'retired'):
        for name in ('ca.pem', 'crl.pem'):
            path = Path('public') / role / phase / name
            assert sha(BUILD / path) == results['key_policy']['roles'][role][phase][name.replace('.pem', '_sha256')]
            files[path] = BUILD / path
keyset = json.loads(Path('config/c2-credentials.local.json').read_text())
credential_values = [value.encode() for row in keyset.values() for value in row.values()]
private_pattern = re.compile(rb'(?m)^-----BEGIN (?:[A-Z0-9]+ )*PRIVATE KEY-----')
with tempfile.TemporaryDirectory(prefix='.a33-convergence-', dir=HD2) as directory:
    staged = Path(directory) / TARGET.name
    manifest = {}
    for relative, source in sorted(files.items()):
        data = source.read_bytes()
        assert not private_pattern.search(data) and all(value not in data for value in credential_values)
        assert relative.suffix in {'.txt', '.md', '.py', '.sh', '.cpp', '.json', '.log', '.cms', '.pem'}
        path = staged / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, path)
        manifest[str(relative)] = hashlib.sha256(data).hexdigest()
    (staged / 'publication-manifest.json').write_text(json.dumps({
        'publication': TARGET.name, 'physical_ARM64': 'pending', 'files': manifest,
    }, indent=2) + '\n')
    staged.rename(TARGET)
assert all(sha(TARGET / name) == value for name, value in manifest.items())
assert {str(p.relative_to(TARGET)) for p in TARGET.rglob('*') if p.is_file()
        and p.name != 'publication-manifest.json'} == set(manifest)
derived = subprocess.check_output([sys.executable, '-B', 'scripts/verify_a33_convergence.py'], cwd=TARGET)
assert json.loads(derived) == results
print(f'A33 HD2 publication verified {len(manifest)} files at {TARGET}')
