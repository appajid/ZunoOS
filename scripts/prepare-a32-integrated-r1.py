#!/usr/bin/env python3
"""Carry the C3 GRUB contract into an isolated C2 rescue-media clone."""
import hashlib
import json
import os
import subprocess
import sys
import tempfile
from contextlib import contextmanager
from pathlib import Path


def run(*args, **kwargs):
    return subprocess.run(args, check=True, **kwargs)


def sha(path, start=0, length=None):
    with path.open('rb') as stream:
        stream.seek(start)
        if length is None:
            return hashlib.file_digest(stream, 'sha256').hexdigest()
        digest = hashlib.sha256()
        while length:
            block = stream.read(min(length, 8 * 1024 * 1024))
            assert block
            digest.update(block)
            length -= len(block)
        return digest.hexdigest()


@contextmanager
def loop(path):
    device = subprocess.check_output(['losetup', '--find', '--show', '--partscan', str(path)], text=True).strip()
    try:
        yield device
    finally:
        run('losetup', '-d', device)


@contextmanager
def mount(device, path):
    path.mkdir()
    run('mount', device, str(path))
    try:
        yield path
        run('sync', '-f', str(path))
    finally:
        run('umount', str(path))


def prepare(arch):
    c2 = Path('evidence/c2-r1')
    base = Path(f'build/a32-integrated-r1/{arch}')
    output = Path(f'evidence/a3.2-integrated-r1/{arch}-media.json')
    output.parent.mkdir(exist_ok=True)
    assert not output.exists() and not (base / 'work.img').exists()
    image = base / 'rescue.img'
    retained = json.loads((c2 / f'{arch}-media-r4.json').read_text())
    layout = json.loads((c2 / f'{arch}-corrected-template.json').read_text())
    assert sha(image) == retained['media_sha256']
    source = Path('config/updates/grub.cfg').read_text()
    start = source.index('set STATE_SCHEMA=1\n')
    end = source.index('set chosen=', start)
    guard = source[start:end]
    original = 'load_env -f ($bootstate)/grub/grubenv ORDER A_OK A_TRY B_OK B_TRY\n'

    with tempfile.TemporaryDirectory(prefix='a32-integrated-') as td, loop(image) as media:
        temp = Path(td)
        with mount(media + 'p3', temp / 'root') as root, mount(media + 'p4', temp / 'payload') as payload:
            template = payload / 'install-template.img'
            pin = root / 'etc/zunoos/install-source.pin'
            assert pin.read_text() == f"{arch} {retained['template_sha256']}\n"
            assert sha(template) == retained['template_sha256'] == layout['template_sha256']
            for name, digest in retained['tools'].items():
                assert sha(root / 'usr/bin' / name) == digest
            with loop(template) as disk, mount(disk + 'p3', temp / 'bootstate') as boot:
                cfg = boot / 'grub/grub.cfg'
                text = cfg.read_text()
                assert text.count(original) == 1 and 'STATE_SCHEMA' not in text
                cfg.write_text(text.replace(original, guard))
                run('grub-script-check', str(cfg))
                envfile = str(boot / 'grub/grubenv')
                run('grub-editenv', envfile, 'set', 'STATE_SCHEMA=1')
                env = subprocess.check_output(['grub-editenv', envfile, 'list'], text=True)
                assert dict(row.split('=', 1) for row in env.splitlines()) == {
                    'ORDER': 'A B', 'A_OK': '1', 'A_TRY': '0', 'B_OK': '0', 'B_TRY': '0',
                    'STATE_SCHEMA': '1',
                }
                cfg_sha = sha(cfg)
            slots = {}
            for name, slot in layout['slots'].items():
                digest = sha(template, slot['offset'], slot['slot_bytes'])
                assert digest == slot['full_slot_sha256']
                slots[name] = digest
            new_pin = sha(template)
            assert new_pin != retained['template_sha256']
            pin.write_text(f'{arch} {new_pin}\n')
            root_used = int(subprocess.check_output(['du', '-sm', str(root)], text=True).split()[0])
            assert root_used == retained['rescue_root_used_MiB']
    rescue_hash = sha(image)
    image.chmod(0o444)
    with (base / 'work.img').open('xb') as work:
        work.truncate(8 * 1024**3)
    run('mkfs.ext4', '-q', '-F', '-m0', '-L', 'ZUNOWORK', str(base / 'work.img'))
    with (base / 'installed-test.img').open('xb') as export:
        export.truncate(layout['template_bytes'])
    output.write_text(json.dumps({
        'architecture': arch, 'retained_rescue_sha256': retained['media_sha256'],
        'retained_template_sha256': retained['template_sha256'],
        'rescue_sha256': rescue_hash, 'template_sha256': new_pin,
        'template_bytes': layout['template_bytes'], 'rescue_bytes': image.stat().st_size,
        'rescue_root_used_mib': root_used, 'tools': retained['tools'],
        'complete_slot_sha256': slots, 'grub_cfg_sha256': cfg_sha,
        'grub_config_source_sha256': sha(Path('config/updates/grub.cfg')),
    }, indent=2) + '\n')
    print('A32_INTEGRATED_MEDIA_READY', arch, flush=True)


if __name__ == '__main__':
    assert len(sys.argv) == 2 and sys.argv[1] in ('amd64', 'arm64')
    os.umask(0o077)
    prepare(sys.argv[1])
