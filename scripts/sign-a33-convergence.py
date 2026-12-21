"""Sign the isolated update bundles and rescue template pins on the host."""
import hashlib
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path


arch = sys.argv[1]
assert arch in ('amd64', 'arm64')
os.umask(0o077)
config = json.loads(Path('config/storage.local.json').read_text())
private = Path(config['workspace']) / '.zuno-custody-private/a33-convergence-r1'
base = Path('build/a33-convergence-r1') / arch
evidence = Path('evidence/a3.3-convergence-r1')
openssl = '/opt/homebrew/opt/openssl@3/bin/openssl'


def ssl(*args):
    result = subprocess.run([openssl, *map(str, args)], capture_output=True, check=True)
    return result.stdout


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


with tempfile.TemporaryDirectory(dir=private) as directory:
    scratch = Path(directory)

    def signed(document, role, generation, detached):
        domain = private / role
        content = scratch / 'document'
        content.write_bytes(document)
        mode = [] if detached else ['-nodetach']
        return ssl('cms', '-sign', '-binary', *mode, '-md', 'sha256', '-in', content,
                   '-signer', domain / f'{generation}.pem', '-inkey', domain / f'{generation}.key.pem',
                   '-passin', f'file:{private / "unlock.local"}', '-certfile', domain / 'ca.pem',
                   '-outform', 'DER')

    def manifest(container, anchor):
        with container.open('rb') as source:
            source.seek(-8, 2)
            length = int.from_bytes(source.read(8), 'big')
            assert 0 < length <= 65536
            source.seek(-length - 8, 2)
            signature = scratch / 'in.cms'
            signature.write_bytes(source.read(length))
        document = ssl('cms', '-verify', '-binary', '-inform', 'DER', '-in', signature,
                       '-CAfile', anchor, '-purpose', 'any')
        return container.stat().st_size - 8 - length, document

    def bundle(container, output, prefix, doc, role, generation):
        assert not output.exists() and 0 < prefix < 512 * 1024**2
        cms = signed(doc, role, generation, False)
        subprocess.run(['cp', '-c', str(container), str(output)], check=True)
        output.chmod(0o600)
        with output.open('r+b') as data:
            data.truncate(prefix)
            data.seek(prefix)
            data.write(cms + len(cms).to_bytes(8, 'big'))
            data.flush()
            os.fsync(data.fileno())
        output.chmod(0o444)

    initial = Path(f'build/c1-r2-{arch}/bundles/positive-mini.raucb')
    size, doc = manifest(initial, Path('build/c1-public-r1/ca.pem'))
    assert f'zunoos-c1-{arch}-qualification-update'.encode() in doc
    for name, role, generation in (('old', 'update', 'old'), ('new', 'update', 'new'),
                                   ('rescue-role', 'rescue', 'new')):
        bundle(initial, base / 'bundles' / f'{name}.raucb', size, doc, role, generation)
    construction = base / 'retired.construction.raucb'
    size, doc = manifest(construction, base / 'construction-cert.pem')
    assert f'sha256={sha(base / "retired.squashfs")}'.encode() in doc
    bundle(construction, base / 'bundles/rotation.raucb', size, doc, 'update', 'new')

    pins = base / 'rescue-signatures'
    pins.mkdir()
    pin = json.loads(Path(f'evidence/a3.2-integrated-r1/{arch}-media.json').read_text())['template_sha256']
    pin_doc = f'ZUNO_RESCUE_PIN_V1\n{arch} {pin}\n'.encode()
    for name, role, generation in (('old', 'rescue', 'old'), ('new', 'rescue', 'new'),
                                   ('update-role', 'update', 'new')):
        (pins / f'{name}.cms').write_bytes(signed(pin_doc, role, generation, True))
    wrong = ('arm64' if arch == 'amd64' else 'amd64')
    (pins / 'wrong-arch.cms').write_bytes(signed(
        f'ZUNO_RESCUE_PIN_V1\n{wrong} {pin}\n'.encode(), 'rescue', 'new', True))
    paths = list((base / 'bundles').glob('*.raucb')) + list(pins.glob('*.cms'))
    files = {str(p.relative_to(base)): sha(p) for p in sorted(paths)}
    (evidence / f'{arch}-signatures.json').write_text(json.dumps({
        'architecture': arch, 'files': files, 'template_sha256': pin,
        'rescue_pin_document_sha256': hashlib.sha256(pin_doc).hexdigest(),
        'private_keys_exported': False,
    }, indent=2) + '\n')
print('A33_SIGNED_READY', arch, flush=True)
