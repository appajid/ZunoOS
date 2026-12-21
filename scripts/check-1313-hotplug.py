"""Verify three USB keyboard and tablet cycles and a cold reopen on the signed desktop."""
import argparse
import hashlib
import json
import re
from functools import partial
import os
from pathlib import Path
import runpy
import struct
import subprocess

scripts = Path(__file__).resolve().parent
previous = runpy.run_path(str(scripts / 'check-1313-input.py'))
devices = runpy.run_path(str(scripts / 'check-1312-r2-hotplug.py'))
release, package, require, read, sha, prior = (
    previous[key] for key in ('release', 'package', 'require', 'read', 'sha', 'prior')
)
reports = release['evidence'] / 'usb-input-hotplug'
bulk = package.parent / 'ZunoOS-1313-r1-hotplug'


version = '1.3.13'


def reopen_both(ui):
    from test_desktop import chord
    ui.event('PAGE id=1', lambda: chord(ui.q, 'ctrl', '1'))
    for name, data, label in [(devices['filename'], devices['note'].encode(), 'note'),
                              (previous['filename'], previous['expected'], 'multilingual')]:
        chord(ui.q, 'ctrl', 'f')
        ui.q.key('esc')
        chord(ui.q, 'ctrl', 'f')
        ui.event(f'SEARCH bytes={len(name)} matches=1', lambda: ui.type_text(name))
        ui.q.key('ret')
        ui.event(f'DOCUMENT_OPEN bytes={len(data)}', lambda: ui.q.key('ret'))
        text = ui.snap(label)
        if label == 'note':
            require(devices['note'] in ' '.join(text.split()), 'Hotplug note preview')
    ui.q.key('esc')


def verify_readback(folder):
    raw = (folder / 'readback.log').read_bytes()
    hashes = {}
    for name, data, tag in [(devices['filename'], devices['note'].encode(), b'DEVICES'),
                            (previous['filename'], previous['expected'], b'NOTE_UTF8')]:
        require(re.findall(tag + rb'_BEGIN(.*?)' + tag + rb'_END', raw, re.S) == [data],
                'Exact saved bytes for ' + name)
        digest = hashlib.sha256(data).hexdigest()
        require((digest + '  ' + name).encode() in raw, 'Independent checksum for ' + name)
        hashes[name] = digest
    require(b'reboot: Power down' in raw, 'Rescue shutdown')
    return hashes


def test(arch):
    index, cms = package / 'release-index.json', package / 'release-index.cms'
    pins = prior['retry']['clean']
    require(sha(index) == pins['index_pin'] and sha(cms) == pins['cms_pin'], 'Reviewed release')
    r = release['r']
    r['verify']['check_index_bytes'](r['openssl'], index.read_bytes(), cms.read_bytes(),
                                     release['trust'], release['enrollment'])
    document = read(index)
    require(document['version'] == version and document['candidate'] == release['candidate'], 'Signed candidate')
    inventory = package / 'inventory/source-inventory.json'
    require(sha(inventory) == document['source_inventory_sha256'], 'Authenticated inventory')
    spec = read(inventory)['architectures'][arch]
    source = read(previous['reports'] / arch / 'result.json')
    require(source['slot'] == 'B' and source['architecture'] == arch and source['version'] == version
            and source['index_sha256'] == sha(index)
            and source['root_readback']['prefix_sha256'] == spec['root_sha256'], 'Verified slot B source')
    parent = previous['bulk'] / arch / 'reopen.qcow2'
    directory = bulk / arch
    directory.mkdir(parents=True, exist_ok=True)
    (reports / arch).mkdir(parents=True, exist_ok=True)
    for phase in ('edit', 'reopen'):
        workflow = devices[phase]
        if version in ('1.3.14', '1.3.16') and phase == 'edit':
            workflow = partial(workflow, capture_keyboard=True)
        if version == '1.3.16' and phase == 'reopen':
            workflow = reopen_both
        base = parent
        prior['session']['desktop']['exercise'](arch, 'desktop', phase, str(parent.with_suffix('')), 'reboot',
            location=(bulk, reports), workflow=workflow, expected_slot='B', expected_version=version)
        parent = directory / (phase + '.qcow2')
        trace = (reports / arch / phase / 'boot.log').read_text()
        require(trace.count('GRUB_SELECT slot=') == 1 and f'HEALTHY slot=B version={version}' in trace and 'HEALTH_FAILED' not in trace and
                'reboot: Power down' in trace, 'Healthy cold boot and shutdown')
        if version == '1.3.16':
            info = json.loads(subprocess.check_output(['qemu-img', 'info', '--output=json', parent]))
            require(not parent.stat().st_mode & 0o222 and not parent.is_symlink()
                    and Path(info['full-backing-filename']).resolve() == base.resolve(), 'Overlay and parent')
            subprocess.run(['qemu-img', 'check', '-q', '-f', 'qcow2', parent], check=True)
            require('GRUB_SELECT slot=B' in trace and 'LOGIN_ACTIVE' in trace and
                    not any(m in trace for m in ('Kernel panic', 'Oops:', 'oom-kill', 'EXT4-fs error',
                    'SQUASHFS error', 'reboot: Restarting system', 'fsck exited with status code 8')),
                    'Desktop health')
        print(arch, phase, 'passed', flush=True)
    cycles = read(reports / arch / 'edit/cycles.json')
    require([row['cycle'] for row in cycles] == [1, 2, 3], 'Three complete cycles')
    extra = {}
    if version == '1.3.16':
        folder = reports / arch / 'reopen'
        previous['keyboard']['audit_text'](arch, parent, folder, candidate=release, check_devices=True)
        extra['notes_sha256'] = verify_readback(folder)
        print(arch, 'both notes verified by rescue', flush=True)
    root = prior['retry']['rollback']['trial']['hash_root'](parent, directory, spec['root_bytes'], 'B')
    require(root == source['root_readback'] and root['prefix_sha256'] == spec['root_sha256'], 'Signed slot readback')
    release['write'](reports / arch / 'result.json', dict(architecture=arch, slot='B', version=version,
        cycles=len(cycles), filename=devices['filename'], reopened_text=devices['note'], root_readback=root,
        index_sha256=sha(index), cms_sha256=sha(cms), **extra))


def verify_keyboard_capture(path, typed):
    capture = path.read_bytes()
    require(len(capture) >= 24 and capture[:4] == bytes.fromhex('d4c3b2a1')
            and struct.unpack_from('<I', capture, 20)[0] == 220, 'Expected a USB Linux mmapped capture')
    reports_in = []
    offset = 24
    while offset < len(capture):
        require(offset + 16 <= len(capture), 'Incomplete pcap header')
        size = struct.unpack_from('<I', capture, offset + 8)[0]
        offset += 16
        require(64 <= size <= len(capture) - offset, 'Incomplete USB record')
        packet = capture[offset:offset + size]
        offset += size
        # Completed interrupt IN transfers on the keyboard's endpoint 1.
        if packet[8:11] == b'C\x01\x81' and len(packet) > 64:
            require(len(packet) == 72 and struct.unpack_from('<i', packet, 28)[0] == 0,
                    'Expected a successful eight-byte keyboard report')
            reports_in.append(packet[64:])
    # Escape closes the menu, then the word is typed. Check each release as well.
    usages = [41] + [44 if c == ' ' else ord(c) - ord('a') + 4 for c in typed]
    expected = []
    for usage in usages:
        expected.extend([bytes([0, 0, usage, 0, 0, 0, 0, 0]), bytes(8)])
    require(reports_in == expected, f'Wrong HID reports in {path.name}')


def review_1316(arch, result):
    from PIL import Image

    folder = reports / arch
    origin = previous['reports'] / arch
    require(result['slot'] == 'B' and result['index_sha256'] == pins['index_pin']
            and result['cms_sha256'] == pins['cms_pin'] and result['filename'] == devices['filename']
            and result['root_readback'] == read(origin / 'result.json')['root_readback'], 'Release and source')
    edit = (folder / 'edit/boot.log').read_text()
    reopened = (folder / 'reopen/boot.log').read_text()
    for log in (edit, reopened):
        require(log.count('GRUB_SELECT slot=') == 1 and 'HEALTHY slot=B version=1.3.16 ' in log and
                'LOGIN_ACTIVE' in log and 'reboot: Power down' in log, 'Healthy cold boot')
    cycles = read(folder / 'edit/cycles.json')
    require([c['cycle'] for c in cycles] == [1, 2, 3] and
            len({c['original_pointer'] for c in cycles}) == 1, 'Three cycles with original tablet')
    menu = 'ZUNO_INPUT_MENU open=1 page=1 field=1'
    require(edit.count(menu) == 6, 'Six menu checks in Files')
    offset = edit.index('LOGIN_ACTIVE')
    for c in cycles:
        require(c['original_pointer'] != c['added_pointer'], 'Separate tablet')
        k = r"event%d\s+- QEMU QEMU USB Keyboard: device " % c['keyboard_event']
        t = r"event%d\s+- QEMU QEMU USB Tablet: device " % c['tablet_event']
        for marker in (k+'is a keyboard', t+'is a pointer', menu, t+'removed', k+'removed', menu):
            hit = re.search(marker, edit[offset:])
            require(hit is not None, 'USB event sequence ' + marker)
            offset += hit.end()
    require('FILE_ACTION kind=5 ok=1' in edit[offset:] and 'FILE_ACTION kind=5' not in reopened,
            'Save after removal and reopen without rewriting')
    offset = reopened.index('LOGIN_ACTIVE')
    for name, data in [(devices['filename'], devices['note'].encode()), (previous['filename'], previous['expected'])]:
        offset = reopened.index(f'SEARCH bytes={len(name)} matches=1', offset)
        offset = reopened.index(f'DOCUMENT_OPEN bytes={len(data)}', offset)
    require(devices['note'] in ' '.join((folder / 'reopen/note.txt').read_text().split()), 'Note preview')
    require(verify_readback(folder / 'reopen') == result['notes_sha256'], 'Read-only note verification')
    def text_line(path):
        with Image.open(path) as img:
            require(img.size == (1024, 768), 'Files screenshot size')
            return img.convert('RGB').crop((288, 215, 980, 250)).tobytes()
    require(text_line(origin / 'reopen/reopened.png') == text_line(folder / 'reopen/multilingual.png'),
            'Previous multilingual note preview changed')


def summarize():
    lines = [f'ZunoOS {version} | USB keyboard and tablet hotplug', '']
    for arch in release['arches']:
        result = read(reports / arch / 'result.json')
        require(result['architecture'] == arch and result['version'] == version and result['cycles'] == 3 and
                result['reopened_text'] == devices['note'], 'Complete architecture result')
        if version in ('1.3.14', '1.3.16'):
            for cycle, (word, _) in enumerate(devices['words'], start=1):
                verify_keyboard_capture(reports / arch / 'edit' / f'test-keyboard-{cycle}.pcap', word)
        if version == '1.3.16':
            review_1316(arch, result)
        lines += [arch + ' QEMU — PASS, three cycles and a cold reopen on slot B',
                  'Signed payload SHA-256  ' + result['root_readback']['prefix_sha256'], '']
    lines += ['The guest compositor identified the added keyboard and tablet and their removal on each cycle.',
              'The added tablet opened the input menu while attached. After removal the original tablet opened it.',
              'Typing continued in the same Files draft across all six device changes per device type on each guest.',
              ('USB captures from each newly attached keyboard show the exact key presses and releases for red, blue and green, respectively.'
               if version in ('1.3.14', '1.3.16') else 'The original keyboard stayed connected, so individual keystrokes cannot be attributed to a specific keyboard.'),
              'After a clean shutdown and a separate cold boot, Files reopened the note and its displayed text matched.',
              '', devices['filename'], devices['note'], '',
              'Each slot B payload matched the signed inventory and both full partitions matched prior verified readbacks.',
              'Physical ARM64 testing remains pending.']
    if version == '1.3.16':
        lines += ['', '13 December 2026 • Signed Managed Alpha 1.3.16',
                  'Each desktop used two vCPUs and 1536 MiB RAM. Original input devices remained attached.',
                  'Typing continued with oak, ash and elm after the added devices were removed.',
                  'The previous multilingual note also reopened with an identical rendered text line.',
                  'Signed rescue read both notes byte for byte on each frozen disk with journal replay disabled.',
                  'All four QEMU overlays passed consistency checks. No signed system files changed.', '']
        for name, digest in result['notes_sha256'].items():
            lines.append(name + '  SHA-256  ' + digest)
        lines += ['Release index SHA-256  ' + pins['index_pin'], 'CMS SHA-256  ' + pins['cms_pin'],
                  'Test disks  ' + str(bulk)]
        for arch in release['arches']:
            log = (reports / arch / 'reopen/readback.log').read_text()
            if 'fsck exited with status code 8' in log:
                require('fsck.ext4: Operation not permitted while trying to open /dev/vda3' in log,
                        'Unexplained rescue filesystem check failure')
                lines.append(arch + ' rescue logged fsck exit 8 on read-only rescue media vda3. The notes were read from vdb6.')
            if 'error: terminal' in log:
                lines.append(arch + ' rescue logged serial console warnings before reaching the rescue prompt.')
    (reports / 'Verified-results.txt').write_text('\n'.join(lines) + '\n')
    manifest = reports / 'Evidence-SHA256SUMS'
    evidence = sorted(p for p in reports.rglob('*') if p.is_file() and p != manifest)
    manifest.write_text(''.join(f'{sha(p)}  {p.relative_to(reports)}\n' for p in evidence))
    subprocess.run(['shasum', '-a', '256', '--quiet', '-c', manifest.name], cwd=reports, check=True)
    print(len(evidence), 'evidence files verified')


if __name__ == '__main__':
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('phase', choices=(*release['arches'], 'summarize'))
    parser.add_argument('--version', choices=('1.3.13', '1.3.14', '1.3.16'), default='1.3.13')
    args = parser.parse_args()
    phase, version = args.phase, args.version
    if version in ('1.3.14', '1.3.16'):
        revision = version.replace('.', '')
        retry = prior['retry']
        pins, release, package, _, _ = retry['rollback'][f'clean_{revision}_paths']()
        prior = {**prior, 'retry': {**retry, 'clean': pins}}
        previous = {**previous, 'bulk': package.parent / f'ZunoOS-{revision}-r1-input', 'reports': release['evidence'] / 'multilingual-input'}
        bulk = package.parent / f'ZunoOS-{revision}-r1-hotplug'
        reports = release['evidence'] / 'usb-input-hotplug'
    if version == '1.3.16':
        require(not any(d.is_symlink() for d in (bulk, reports, previous['bulk'], previous['reports'])), 'Gate paths')
        require(sha(previous['reports'] / 'Evidence-SHA256SUMS') ==
                '6a28471617cd6cc712fae0fece27b2ff9c645d9e80bd8585ffc1324f5adaa413', 'Multilingual evidence')
        subprocess.run(['shasum','-a','256','--quiet','-c','Evidence-SHA256SUMS'], cwd=previous['reports'], check=True)
        if phase != 'summarize':
            require(all(not p.exists() and not p.is_symlink() for p in (bulk / phase, reports / phase)),
                    'Preserve earlier hotplug run')
    if phase == 'summarize':
        summarize()
    else:
        test(phase)
