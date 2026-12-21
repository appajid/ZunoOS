"""Qualify the native file editor and collision-safe Trash recovery over three cold boots."""
import argparse
import json
import os
from pathlib import Path
import runpy
import subprocess

from test_desktop import chord

scripts = Path(__file__).resolve().parent
session = runpy.run_path(str(scripts / 'check-1312-r2-session.py'))
release = session['release']
require = release['require']
bulk = release['package'].parent / 'ZunoOS-1312-r2-files'
reports = release['evidence'] / 'native-files'
name = 'maple.txt'
restored = 'willow.txt'
original = 'Amber leaves in autumn'
replacement = 'Silver clouds over water'


def show_files(ui):
    ui.event('PAGE id=1', lambda: chord(ui.q, 'ctrl', '1'))


def go_home(ui):
    ui.event('PAGE id=0', lambda: ui.q.key('esc'))


def save(ui, body):
    chord(ui.q, 'ctrl', 'n')
    ui.type_text(name)
    ui.q.key('tab')
    ui.type_text(body)
    ui.event('FILE_ACTION kind=5 ok=1', lambda: chord(ui.q, 'ctrl', 's'))


def check_preview(ui, text, label):
    visible = ' '.join(ui.snap(label).split())
    require(text in visible, f'{label}: expected text missing from visible preview')


def create(ui):
    show_files(ui)
    save(ui, original)
    ui.q.key('tab')
    ui.event('FILE_ACTION kind=4 ok=1', lambda: ui.q.key('delete'))
    save(ui, replacement)
    ui.event('TRASH_OPEN count=1', lambda: ui.q.key('f4'))
    ui.event('TRASH_PREVIEW ok=1', lambda: ui.q.key('ret'))
    check_preview(ui, original, 'original-in-trash')
    go_home(ui)


def recover(ui):
    ui.event('TRASH_OPEN count=1', lambda: ui.q.key('f4'))
    ui.event('TRASH_PREVIEW ok=1', lambda: ui.q.key('ret'))
    check_preview(ui, original, 'persisted-trash')
    ui.q.key('tab')
    ui.q.key('ret')
    ui.event('TRASH_RESTORE moved=0 durable=0 count=1', lambda: ui.q.key('ret'))
    ui.snap('name-collision')
    chord(ui.q, 'shift', 'tab')
    for _ in name:
        ui.q.key('backspace')
    ui.type_text(restored)
    ui.q.key('ret')
    ui.event('TRASH_RESTORE moved=1 durable=1 count=0', lambda: ui.q.key('ret'))
    go_home(ui)


def reopen(ui):
    show_files(ui)
    for filename, body, label in [(name, replacement, 'replacement'), (restored, original, 'recovered')]:
        chord(ui.q, 'ctrl', 'f')
        ui.q.key('esc')
        chord(ui.q, 'ctrl', 'f')
        ui.event(f'SEARCH bytes={len(filename)} matches=1', lambda: ui.type_text(filename))
        ui.q.key('ret')
        ui.event(f'DOCUMENT_OPEN bytes={len(body)}', lambda: ui.q.key('ret'))
        check_preview(ui, body, label)
    ui.event('TRASH_OPEN count=0', lambda: ui.q.key('f4'))
    ui.snap('empty-trash')
    go_home(ui)


def run(arch, attempt, resume_reopen=None):
    expected = session['authenticated_slot_b_digest'](arch)
    directory = bulk / arch
    directory.mkdir(parents=True, exist_ok=True)
    (reports / arch).mkdir(parents=True, exist_ok=True)
    parent = str(session['bulk'] / arch / 'session-1')
    labels = []
    for workflow in (create, recover, reopen):
        label = f'{workflow.__name__}-{attempt}'
        if resume_reopen and workflow != reopen:
            label = f'{workflow.__name__}-{resume_reopen}'
            source = directory / (label + '.qcow2')
            require(source.is_file() and not source.stat().st_mode & 0o222, 'Frozen completed phase required')
            require('reboot: Power down' in (reports / arch / label / 'boot.log').read_text(), 'Incomplete setup')
            labels.append(label)
            parent = label
            continue
        session['desktop']['exercise'](arch, 'desktop', label, parent, 'reboot', location=(bulk, reports),
                                      workflow=workflow, expected_slot='B', expected_version='1.3.12')
        log = (reports / arch / label / 'boot.log').read_text()
        require(log.count('GRUB_SELECT slot=') == 1 and 'HEALTH_FAILED' not in log, 'Unexpected boot')
        labels.append(label)
        parent = label
    root = session['retry']['rollback']['trial']['hash_root'](directory / (parent + '.qcow2'), directory, 0, 'B')
    require(root['bytes'] == 2**30 and root['partition_sha256'] == expected, 'Signed slot readback')
    result = dict(arch=arch, boots=labels, original_restored_as=restored, replacement_preserved_as=name,
                  index_sha256=release['sha'](release['package'] / 'release-index.json'), slot_B_sha256=expected)
    (reports / arch / parent / 'result.json').write_text(json.dumps(result, indent=2) + '\n')
    print(arch, 'native Files and Trash gate passed', flush=True)


def summarize(attempt):
    report_lines = ['Signed ZunoOS 1.3.12 revision 2 • Native Files and Trash recovery', '',
                    'Both QEMU guests used a disposable child of the confirmed slot B session disk.',
                    'All file operations were performed at the ordinary desktop with the keyboard.',
                    '', 'Boot 1: Save maple.txt with the original text, move it to Trash, and save a new maple.txt.',
                    'Boot 2: Preview the original in Trash. Verify restore refuses the occupied name.',
                    '        Restore the original as willow.txt and confirm that the directory changes are durable.',
                    'Boot 3: Search for and reopen each file in Files. Confirm the Trash is empty.', '',
                    f'maple.txt    {replacement}', f'willow.txt   {original}', '']
    files = []
    for arch in release['arches']:
        record = json.loads((reports / arch / f'reopen-{attempt}' / 'result.json').read_bytes())
        parent = session['bulk'] / arch / 'session-1.qcow2'
        for phase in record['boots']:
            image = bulk / arch / (phase + '.qcow2')
            info = json.loads(subprocess.check_output(['qemu-img', 'info', '--output=json', image]))
            require(Path(info['full-backing-filename']).resolve() == parent.resolve(), 'Unexpected disk lineage')
            parent = image
            files.extend(p for p in (reports / arch / phase).iterdir() if p.is_file())
        if record['boots'][0].split('-')[-1] != str(attempt):
            report_lines.append(f'{arch}: Final reopen ran on a fresh child of the original completed recovery disk.')
        report_lines.append(f'{arch} QEMU   PASS   Full slot B SHA-256  {record["slot_B_sha256"]}')
    report_lines += ['', 'Each 1 GiB slot B matched the reference in the authenticated release index inventory.',
                     'Evidence includes screenshots, recognized text, serial logs, and the per-architecture test records.',
                     'The initial reopen harness waited for a Home event that Files does not emit on Escape.',
                     'The corrected workflow searched for both documents from Files. The signed system was unchanged.',
                     'Two virtual CPUs and 1536 MiB RAM per guest. Physical ARM64 testing remains pending.',
                     'Beta admission is open.', '', 'Release-index SHA-256  ' + record['index_sha256']]
    report = reports / 'Verified-results.txt'
    report.write_text('\n'.join(report_lines) + '\n')
    files.append(report)
    manifest = reports / 'Evidence-SHA256SUMS'
    manifest.write_text(''.join(f"{release['sha'](p)}  {p.relative_to(reports)}\n" for p in sorted(files)))
    subprocess.run(['shasum', '-a', '256', '--quiet', '-c', manifest.name], cwd=reports, check=True)
    print(f'{len(files)} evidence files verified')


if __name__ == '__main__':
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('arch', choices=['amd64', 'arm64', 'summarize'])
    parser.add_argument('attempt', type=int)
    parser.add_argument('--resume-reopen', type=int, help='Reuse the completed create and recover disks from this attempt')
    args = parser.parse_args()
    if args.arch == 'summarize':
        summarize(args.attempt)
    else:
        run(args.arch, args.attempt, args.resume_reopen)
