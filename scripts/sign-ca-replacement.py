"""Authorize exact replacement artifacts with separate transport and bootstrap keys."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile


arch, mode = sys.argv[1:]
assert arch in ('amd64', 'arm64') and mode in ('updates', 'pins', 'new-pins', 'rescue')
os.umask(0o077)
config = json.loads(Path('config/storage.local.json').read_text())
private = Path(config['workspace']) / '.zuno-custody-private/a33-ca-replacement-r1'
build = Path('build/a33-ca-replacement-r1')
base = build / arch
openssl = '/opt/homebrew/opt/openssl@3/bin/openssl'
evidence = Path('evidence/a3.3-ca-replacement-r1')


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def ssl(*args):
    return subprocess.run([openssl, *map(str, args)], capture_output=True, check=True).stdout


def sign(document, role, detached=False):
    authority = private / role
    with tempfile.TemporaryDirectory(dir=private) as folder:
        doc = Path(folder) / 'input'
        doc.write_bytes(document)
        return ssl('cms', '-sign', '-binary', *([] if detached else ['-nodetach']),
                   '-md', 'sha256', '-in', doc, '-signer', authority / 'leaf.pem',
                   '-inkey', authority / 'leaf.key.pem', '-certfile', authority / 'ca.pem',
                   '-passin', f'file:{private / "unlock.local"}', '-outform', 'DER')


def binding(role, source, target):
    return (f'ZUNO_CA_REPLACEMENT_V1\narch={arch}\nrole={role}\n'
            f'from-policy={sha(build / "public" / source / "keyring.pem")}\n'
            f'to-policy={sha(build / "public" / target / "keyring.pem")}\n')


def container(source, anchor):
    with source.open('rb') as file:
        file.seek(-8, 2)
        size = int.from_bytes(file.read(8), 'big')
        assert 0 < size <= 65536
        file.seek(-size - 8, 2)
        signature = file.read(size)
    with tempfile.TemporaryDirectory(dir=private) as folder:
        sig = Path(folder) / 'signature'
        sig.write_bytes(signature)
        doc = ssl('cms', '-verify', '-binary', '-inform', 'DER', '-in', sig, '-CAfile', anchor, '-purpose', 'any')
    return source.stat().st_size - size - 8, doc


def write_bundle(source, length, document, name, role):
    destination = base / 'bundles' / f'{name}.raucb'
    assert not destination.exists()
    signature = sign(document, role)
    subprocess.run(['cp', '-c', str(source), str(destination)], check=True)
    destination.chmod(0o600)
    with destination.open('r+b') as file:
        file.truncate(length)
        file.seek(length)
        file.write(signature + len(signature).to_bytes(8, 'big'))
        file.flush()
        os.fsync(file.fileno())
    destination.chmod(0o444)


def output(folder, name, document, role, detached=False):
    path = base / folder / f'{name}.cms'
    with path.open('xb') as file:
        file.write(sign(document, role, detached))


if mode == 'updates':
    (base / 'authorizations').mkdir()
    miniature = Path(f'build/c1-r2-{arch}/bundles/positive-mini.raucb')
    mini_size, mini = container(miniature, Path('build/c1-public-r1/ca.pem'))
    transition = base / 'new.construction.raucb'
    full_size, full = container(transition, base / 'construction-cert.pem')
    root_sha = sha(base / 'new.squashfs')
    assert f'sha256={root_sha}\n'.encode() in full
    docs = {}
    for version, source, size, manifest in (('test', miniature, mini_size, mini),
                                            ('bridge', transition, full_size, full)):
        manifest_sha = hashlib.sha256(manifest).hexdigest()
        docs[version] = manifest_sha
        for phase in ('old', 'new'):
            name = f'{phase}-test' if version == 'test' else f'bridge-{phase}'
            operator = f'{phase}-update'
            write_bundle(source, size, manifest, name, operator)
            approved = (binding('update-ca', operator, 'new-update') +
                        f'manifest-sha256={manifest_sha}\n').encode()
            output('authorizations', name, approved, 'bootstrap')
            if name == 'old-test':
                output('authorizations', 'self', approved, operator)
                other = 'arm64' if arch == 'amd64' else 'amd64'
                output('authorizations', 'wrong-arch',
                       approved.replace(f'arch={arch}\n'.encode(), f'arch={other}\n'.encode()), 'bootstrap')
                output('authorizations', 'wrong-payload',
                       approved.replace(manifest_sha.encode(), b'0' * 64), 'bootstrap')
    (evidence / f'{arch}-update-signing.json').write_text(json.dumps({
        'architecture': arch, 'root_sha256': root_sha, 'manifests': docs,
        'bundles': {p.name: sha(p) for p in (base / 'bundles').glob('*.raucb')},
        'approvals': {p.name: sha(p) for p in (base / 'authorizations').glob('*.cms')},
    }, indent=2) + '\n')
elif mode in ('pins', 'new-pins'):
    if mode == 'pins':
        (base / 'pins').mkdir()
        source_pin = json.loads(Path(f'evidence/a3.2-integrated-r1/{arch}-media.json').read_text())['template_sha256']
    else:
        source_pin = (base / 'rescue-new-template.sha256').read_text().strip()
    doc = f'ZUNO_RESCUE_PIN_V1\n{arch} {source_pin}\n'.encode()
    for name, role in (('old', 'old-rescue'), ('new', 'new-rescue'), ('update-role', 'new-update')):
        output('pins', name if mode == 'pins' else f'new-pin-{name}', doc, role, detached=True)
else:
    media = base / 'rescue-new.img'
    digest = sha(media)
    approved = (binding('rescue-media', 'old-rescue', 'new-rescue') +
                f'media-bytes={media.stat().st_size}\nmedia-sha256={digest}\n').encode()
    output('pins', 'rescue-approve', approved, 'bootstrap')
    output('pins', 'rescue-self', approved, 'old-rescue')
    other = 'arm64' if arch == 'amd64' else 'amd64'
    output('pins', 'rescue-wrong-arch',
           approved.replace(f'arch={arch}\n'.encode(), f'arch={other}\n'.encode()), 'bootstrap')
    output('pins', 'rescue-wrong-digest', approved.replace(digest.encode(), b'0' * 64), 'bootstrap')
    (evidence / f'{arch}-rescue-signing.json').write_text(json.dumps({
        'architecture': arch, 'replacement_media_sha256': digest,
        'replacement_template_sha256': (base / 'rescue-new-template.sha256').read_text().strip(),
        'media_bytes': media.stat().st_size, 'approvals': {p.name: sha(p) for p in (base / 'pins').glob('*.cms')},
    }, indent=2) + '\n')
print('CA_REPLACEMENT_SIGNED_READY', arch, mode, flush=True)
