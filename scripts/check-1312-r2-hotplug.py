"""Test repeated USB input hotplug during a native Files editing session."""
import argparse
import json
import os
from pathlib import Path
import re
import runpy
import subprocess

from test_desktop import chord

scripts = Path(__file__).resolve().parent
session = runpy.run_path(str(scripts / 'check-1312-r2-session.py'))
release, require = session['release'], session['require']
bulk = release['package'].parent / 'ZunoOS-1312-r2-hotplug'
reports = release['evidence'] / 'usb-input-hotplug'
filename = 'devices.txt'
words = [(' red', ' oak'), (' blue', ' ash'), (' green', ' elm')]
note = 'start' + ''.join(a + b for a, b in words)


def pointers(q):
    return {mouse['index'] for mouse in q.execute('query-mice') if mouse['absolute']}


def click_menu(ui, pointer):
    ui.q.execute('human-monitor-command', {'command-line': f'mouse_set {pointer}'})
    selected = [m['index'] for m in ui.q.execute('query-mice') if m['current'] and m['absolute']]
    require(selected == [pointer], 'Requested tablet is active')
    ui.event('ZUNO_INPUT_MENU open=1 page=1 field=1', lambda: ui.click(925, 16))
    ui.q.key('esc')


def edit(ui, *, capture_keyboard=False):
    ui.event('PAGE id=1', lambda: chord(ui.q, 'ctrl', '1'))
    chord(ui.q, 'ctrl', 'n')
    ui.type_text(filename)
    ui.q.key('tab')
    ui.type_text('start')
    original, = pointers(ui.q)
    transitions = []
    start = ui.guest.log.stat().st_size
    for cycle, (attached_word, removed_word) in enumerate(words, 1):
        keyboard = f'test-keyboard-{cycle}'
        tablet = f'test-tablet-{cycle}'
        def add(driver, identifier, event):
            device = {'driver': driver, 'id': identifier}
            if capture_keyboard and driver == 'usb-kbd':
                device['pcap'] = str(ui.out / (identifier + '.pcap'))
            ui.event(event, lambda: ui.q.execute('device_add', device))

        def remove(identifier, event):
            ui.event(event, lambda: ui.q.execute('device_del', {'id': identifier}))

        add('usb-kbd', keyboard, 'QEMU QEMU USB Keyboard: device is a keyboard')
        add('usb-tablet', tablet, 'QEMU QEMU USB Tablet: device is a pointer')
        additional, = pointers(ui.q) - {original}
        click_menu(ui, additional)
        ui.type_text(attached_word)
        remove(tablet, 'QEMU QEMU USB Tablet: device removed')
        remove(keyboard, 'QEMU QEMU USB Keyboard: device removed')
        require(pointers(ui.q) == {original}, 'Original absolute pointer inventory restored')
        click_menu(ui, original)
        ui.type_text(removed_word)
        transitions.append(dict(cycle=cycle, original_pointer=original, added_pointer=additional))
    trace = ui.guest.log.read_bytes()[start:].decode()
    for kind, role in [('Tablet', 'pointer'), ('Keyboard', 'keyboard')]:
        events = re.findall(r'event(\d+)\s+- QEMU QEMU USB ' + kind + r': device (is a ' + role + '|removed)', trace)
        require(len(events) == 2 * len(words), 'Missing or unexpected guest input transitions')
        for i, row in enumerate(transitions):
            added, removed = events[i*2:i*2+2]
            require(added[1] == 'is a ' + role and removed == (added[0], 'removed'), 'Guest device identity changed')
            row[kind.lower() + '_event'] = int(added[0])
    require(not any(x in trace for x in ('GREETER_FRAME', 'SESSION_LOGOUT', 'CLEANUP_COMPLETE', 'GRUB_SELECT')),
            'Session restarted during device changes')
    (ui.out / 'cycles.json').write_text(json.dumps(transitions, indent=2) + '\n')
    ui.event('FILE_ACTION kind=5 ok=1', lambda: chord(ui.q, 'ctrl', 's'))
    ui.q.key('esc')
    ui.q.key('esc')


def reopen(ui):
    ui.event('PAGE id=1', lambda: chord(ui.q, 'ctrl', '1'))
    chord(ui.q, 'ctrl', 'f')
    ui.event(f'SEARCH bytes={len(filename)} matches=1', lambda: ui.type_text(filename))
    ui.q.key('ret')
    ui.event(f'DOCUMENT_OPEN bytes={len(note)}', lambda: ui.q.key('ret'))
    require(note in ' '.join(ui.snap('note').split()), 'Reopened text differs from the typed text')
    ui.q.key('esc')


def run(arch, attempt):
    expected = session['authenticated_slot_b_digest'](arch)
    directory = bulk / arch
    directory.mkdir(parents=True, exist_ok=True)
    (reports / arch).mkdir(parents=True, exist_ok=True)
    parent = str(session['bulk'] / arch / 'session-1')
    for workflow in (edit, reopen):
        label = f'{workflow.__name__}-{attempt}'
        session['desktop']['exercise'](arch, 'desktop', label, parent, 'reboot', location=(bulk, reports),
                                      expected_version='1.3.12', expected_slot='B', workflow=workflow)
        parent = label
    root = session['retry']['rollback']['trial']['hash_root'](directory / (label+'.qcow2'), directory, 0, 'B')
    require(root['bytes'] == 2**30 and root['partition_sha256'] == expected, 'Signed slot readback')
    (reports / arch / label / 'result.json').write_text(json.dumps(dict(architecture=arch, note=note,
        cycles=len(words), slot_B_sha256=expected, index_sha256=release['sha'](release['package'] / 'release-index.json')),
        indent=2) + '\n')
    print(arch, 'three device cycles and cold reopen passed', flush=True)


def summarize(attempt):
    files = []
    lines = ['8 December 2026 • Signed ZunoOS 1.3.12 revision 2 • USB input hotplug', '']
    for arch in release['arches']:
        for phase in ('edit', 'reopen'):
            folder = reports / arch / f'{phase}-{attempt}'
            files.extend(p for p in folder.iterdir() if p.is_file())
        result = json.loads((folder / 'result.json').read_bytes())
        require(result['architecture'] == arch and result['cycles'] == 3 and result['note'] == note, 'Case receipt')
        lines.append(f'{arch} QEMU   PASS   3 cycles   Full B partition SHA-256  {result["slot_B_sha256"]}')
    lines += ['', 'On each guest, a user logged in to confirmed slot B and started a note in Files. During each',
              'cycle the compositor detected an added USB keyboard and tablet and then removal of those same',
              'event devices. The added tablet opened the input menu, and the original tablet opened it after',
              'removal. Each menu opened with the editor field active. Keyboard input appended different words',
              'before and after removal without a session restart. The original keyboard remained attached.',
              'This checks continuity of typing. It does not attribute each keystroke to a particular keyboard.',
              '', f'After cold boot, Files reopened {filename} with the full text "{note}".',
              'Both entire 1 GiB slot B partitions matched their authenticated release inventory references.',
              'Physical ARM64 testing remains pending. Beta admission is open.', '',
              'Release-index SHA-256  ' + result['index_sha256']]
    report = reports / 'Verified-results.txt'
    report.write_text('\n'.join(lines) + '\n')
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
    args = parser.parse_args()
    if args.arch == 'summarize':
        summarize(args.attempt)
    else:
        run(args.arch, args.attempt)
