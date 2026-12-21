"""Verify multilingual text entry, cold-boot reopen and exact stored bytes on revision 2."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import runpy
import subprocess
import tempfile
import time

from test_desktop import chord

scripts = Path(__file__).resolve().parent
session = runpy.run_path(str(scripts / 'check-1312-r2-session.py'))
release, require = session['release'], session['require']
bulk = release['package'].parent / 'ZunoOS-1312-r2-input'
reports = release['evidence'] / 'multilingual-input'
filename = 'language-note.txt'
samples = ('kdk', 'क्क', 'క్క', 'க்க', 'ಕ್ಕ', 'ക്ക')
expected = ('é' + ''.join(samples)).encode('utf-8')
digest = hashlib.sha256(expected).hexdigest()


def select_layout(ui, index):
    ui.event('ZUNO_INPUT_MENU open=1', lambda: ui.click(925, 16))
    ui.q.key('home')
    for _ in range(index):
        ui.q.key('down')
    ui.event(f'ZUNO_INPUT_SELECTED id={index} saved=1', lambda: ui.q.key('ret'))
    time.sleep(.25)


def compose(ui):
    tablet = next(mouse for mouse in ui.q.execute('query-mice') if mouse['absolute'])
    ui.q.execute('human-monitor-command', {'command-line': f'mouse_set {tablet["index"]}'})
    require(any(m['absolute'] and m['current'] for m in ui.q.execute('query-mice')), 'Absolute pointer')
    ui.event('PAGE id=1', lambda: chord(ui.q, 'ctrl', '1'))
    chord(ui.q, 'ctrl', 'n')
    ui.type_text(filename)
    ui.q.key('tab')
    for key in ('alt_r', 'apostrophe', 'e'):
        ui.q.key(key)
    for index in range(len(samples)):
        select_layout(ui, index)
        ui.type_text('kdk')
    select_layout(ui, 0)
    ui.event('FILE_ACTION kind=5 ok=1', lambda: chord(ui.q, 'ctrl', 's'))
    ui.snap('saved')
    ui.q.key('esc')
    ui.q.key('esc')


def reopen(ui):
    ui.event('PAGE id=1', lambda: chord(ui.q, 'ctrl', '1'))
    chord(ui.q, 'ctrl', 'f')
    ui.event(f'SEARCH bytes={len(filename)} matches=1', lambda: ui.type_text(filename))
    ui.q.key('ret')
    ui.event(f'DOCUMENT_OPEN bytes={len(expected)}', lambda: ui.q.key('ret'))
    ui.snap('reopened')
    ui.q.key('esc')


def audit_text(arch, image, folder, *, candidate=release, check_devices=False):
    vm = session['retry']['rollback']['trial']['support']
    require(not image.stat().st_mode & 0o222, 'Frozen observation disk')
    rescue = candidate['package'] / 'media' / arch / 'managed-alpha-rescue.img'
    index = json.loads((candidate['package'] / 'release-index.json').read_bytes())
    entry, = [row for row in index['artifacts'] if row['path'] == rescue.relative_to(candidate['package']).as_posix()]
    require(candidate['sha'](rescue) == entry['sha256'], 'Authenticated rescue medium')
    keys = json.loads((scripts.parent / 'config/c2-credentials.local.json').read_text())[arch]
    # Only publish the observer log after the existing credential check.
    with tempfile.TemporaryDirectory() as tmp:
        log = Path(tmp) / 'readback.log'
        g = vm['Guest'](arch, rescue, log, Path(tmp), vm['disk_args'](image, 'qcow2', 'input-test', True),
                        readonly=True, prioritize_os_disk=True)
        try:
            vm['prompt'](g)
            vm['check'](g, 'test "$(cat /sys/block/vdb/serial)" = input-test; test "$(blockdev --getro /dev/vdb)" = 1')
            g.send('IFS= read -r key; printf %s "$key" | cryptsetup open --readonly --key-file - /dev/vdb6 inputstate && echo STATE_OPEN; unset key')
            g.send(keys['disk'])
            g.wait('STATE_OPEN')
            extra = ''
            if check_devices:
                extra = ('test -f devices.txt; test ! -L devices.txt; '
                         'printf DEVICES_BEGIN; cat devices.txt; printf "DEVICES_END\\n"; sha256sum devices.txt; ')
            vm['check'](g, f'mkdir /run/readback; mount -o ro,noload /dev/mapper/inputstate /run/readback; '
                        f'cd /run/readback/zuno-user; test -f {filename}; test ! -L {filename}; '
                        f'test "$(wc -c < {filename})" -eq {len(expected)}; '
                        f'printf NOTE_UTF8_BEGIN; cat {filename}; printf "NOTE_UTF8_END\\n"; sha256sum {filename}; '
                        f'echo "{digest}  {filename}" | sha256sum -c; {extra}cd /; umount /run/readback; cryptsetup close inputstate')
            g.shutdown('poweroff -f')
        finally:
            g.close()
        runpy.run_path(str(scripts / 'run-rc2-signed.py'))['credentials_absent'](log, keys)
        require(f'{digest}  {filename}'.encode() in log.read_bytes(), 'Measured note hash')
        (folder / 'readback.log').write_bytes(log.read_bytes())


def run(arch, attempt):
    root = session['authenticated_slot_b_digest'](arch)
    directory = bulk / arch
    directory.mkdir(parents=True, exist_ok=True)
    (reports / arch).mkdir(parents=True, exist_ok=True)
    parent = str(session['bulk'] / arch / 'session-1')
    for fn in (compose, reopen):
        label = f'{fn.__name__}-{attempt}'
        session['desktop']['exercise'](arch, 'desktop', label, parent, 'reboot', location=(bulk, reports),
                                      expected_version='1.3.12', expected_slot='B', workflow=fn)
        parent = label
    image = directory / (label + '.qcow2')
    folder = reports / arch / label
    audit_text(arch, image, folder)
    readback = session['retry']['rollback']['trial']['hash_root'](image, directory, 0, 'B')
    require(readback['bytes'] == 2**30 and readback['partition_sha256'] == root, 'Signed slot readback')
    (folder / 'result.json').write_text(json.dumps(dict(arch=arch, text=expected.decode(), bytes=len(expected),
        note_sha256=digest, slot_B_sha256=root, index_sha256=release['sha'](release['package'] / 'release-index.json')),
        indent=2, ensure_ascii=False) + '\n')
    print(arch, 'six layouts, cold reopen and UTF-8 readback passed', flush=True)


def summarize(attempt):
    files = []
    lines = ['8 December 2026 • Signed ZunoOS 1.3.12 revision 2', 'Multilingual input and note persistence', '']
    for arch in release['arches']:
        for phase in ('compose', 'reopen'):
            folder = reports / arch / f'{phase}-{attempt}'
            files.extend(p for p in folder.iterdir() if p.is_file())
        result = json.loads((folder / 'result.json').read_bytes())
        require(result['arch'] == arch and result['note_sha256'] == digest, 'UTF-8 result')
        lines.append(f'{arch} QEMU   PASS   Full slot B SHA-256  {result["slot_B_sha256"]}')
    lines += ['', 'On healthy slot B, the native Files editor accepted a Compose accent followed by the physical',
              'keys K, D, K (unshifted) in English, Hindi, Telugu, Tamil, Kannada and Malayalam, selected',
              'from the desktop input menu. English was restored before saving. On a separate cold boot,',
              'Files found and reopened the saved document on B. The observer booted the matching signed',
              'rescue medium with the powered-off disk attached read-only and journal replay disabled.',
              f'File: {filename}', f'Expected and verified text: {expected.decode()}',
              f'UTF-8 length: {len(expected)} bytes', f'File SHA-256: {digest}',
              '', 'Both full B partitions matched the authenticated release inventory after the final boot.',
              'Coverage is one input sequence per layout and one composed character. Physical ARM64 testing',
              'remains pending. Beta admission is open.', '', 'Release-index SHA-256  ' + result['index_sha256']]
    report = reports / 'Verified-results.txt'
    report.write_text('\n'.join(lines) + '\n')
    files.append(report)
    manifest = reports / 'Evidence-SHA256SUMS'
    manifest.write_text(''.join(f"{release['sha'](p)}  {p.relative_to(reports)}\n" for p in sorted(files)))
    subprocess.run(['shasum', '-a', '256', '--quiet', '-c', manifest.name], cwd=reports, check=True)
    print(f'{len(files)} evidence files verified')


if __name__ == '__main__':
    os.umask(0o077)
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('arch', choices=['amd64', 'arm64', 'summarize'])
    p.add_argument('attempt', type=int)
    args = p.parse_args()
    if args.arch == 'summarize':
        summarize(args.attempt)
    else:
        run(args.arch, args.attempt)
