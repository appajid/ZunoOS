"""Verify Settings window sizing and keyboard focus on the signed revision 2 desktop."""
import argparse
import json
import os
from pathlib import Path
import runpy
import struct
import subprocess

from test_desktop import chord

scripts = Path(__file__).resolve().parent
session = runpy.run_path(str(scripts / 'check-1312-r2-session.py'))
release = session['release']
require = release['require']
profiles = {'standard': (1024, 768, 1), 'wide': (1280, 800, 1), 'double': (2048, 1536, 2)}
bulk = release['package'].parent / 'ZunoOS-1312-r2-display'
reports = release['evidence'] / 'display-and-keyboard'


def settings_workflow(out, width, height, scale, version):
    logical = (width // scale, height // scale)
    normal = 'role=settings width=800 height=680 maximized=0 activated=1'
    maximized = f'role=settings width={logical[0]} height={logical[1]} maximized=1'

    def capture(ui, name):
        words = ui.snap(name).lower()
        require('telugu' in words and 'tamil' in words, 'Visible keyboard list in ' + name)
        with (out / (name + '.png')).open('rb') as image:
            header = image.read(24)
        require(header[:8] == b'\x89PNG\r\n\x1a\n' and struct.unpack('>II', header[16:24]) == (width, height),
                'Unexpected QEMU scanout dimensions')

    def check_focus(ui):
        ui.event('ZUNO_M152_SETTINGS_FOCUS index=0', lambda: ui.q.key('home'))
        for index in (6, 5, 4, 3, 2, 1, 0):
            ui.event(f'ZUNO_M152_SETTINGS_FOCUS index={index}', lambda: chord(ui.q, 'shift', 'tab'))
        for index in (1, 2, 3, 4, 5, 6, 0):
            ui.event(f'ZUNO_M152_SETTINGS_FOCUS index={index}', lambda: ui.q.key('tab'))

    def workflow(ui):
        require(f'logical={logical[0]}x{logical[1]} scale={scale}' in ui.guest.log.read_text(), 'Logical desktop scale')
        ui.event(normal, lambda: chord(ui.q, 'ctrl', '2'))
        ui.event('ZUNO_INPUT_SETTINGS_OPEN source=ui', lambda: ui.q.key('k'))
        check_focus(ui)
        ui.event(maximized, lambda: ui.q.key('f10'))
        check_focus(ui)
        capture(ui, 'maximized')
        ui.event(normal, lambda: ui.q.key('f10'))
        check_focus(ui)
        capture(ui, 'restored')
        ui.q.key('esc')
        ui.event('FOCUS_ENTER', lambda: ui.q.key('esc'))
        ui.event('SYSTEM_SNAPSHOT valid=1', lambda: ui.q.key('f12'))
        require(f'version={version} slot=B' in ui.guest.wait('\n').decode(), 'Signed desktop version and slot')
        ui.q.key('esc')

    return workflow


def check(arch, profile, attempt, expected):
    width, height, scale = profiles[profile]
    logical = (width // scale, height // scale)
    label = f'{profile}-{attempt}'
    out = reports / arch / label
    scratch = bulk / arch
    scratch.mkdir(parents=True, exist_ok=True)
    out.parent.mkdir(parents=True, exist_ok=True)
    parent = session['bulk'] / arch / 'session-1'
    workflow = settings_workflow(out, width, height, scale, '1.3.12')
    session['desktop']['exercise'](arch, 'desktop', label, str(parent), 'reboot', location=(bulk, reports),
                                  expected_version='1.3.12', expected_slot='B',
                                  display_size=(width, height), workflow=workflow)
    trace = (out / 'boot.log').read_text()
    require(trace.count('GRUB_SELECT slot=') == 1 and 'HEALTH_FAILED' not in trace, 'Boot health')
    digest = session['retry']['rollback']['trial']['hash_root'](scratch / (label + '.qcow2'), scratch, 0, 'B')
    require(digest['bytes'] == 2**30 and digest['partition_sha256'] == expected, 'Authenticated slot B')
    (out / 'result.json').write_text(json.dumps(dict(architecture=arch, profile=profile, scale=scale,
        physical=[width, height], logical=logical, restored=[800, 680], slot_B_sha256=expected,
        index_sha256=release['sha'](release['package'] / 'release-index.json')), indent=2) + '\n')
    print(arch, profile, 'passed', flush=True)


def summarize(attempt):
    lines = ['ZunoOS 1.3.12 revision 2 • Settings display scaling and keyboard navigation', '',
             'Physical scanout    Logical desktop    Scale   x86-64 BIOS QEMU   ARM64 UEFI QEMU']
    files = []
    for profile, (width, height, scale) in profiles.items():
        for arch in release['arches']:
            folder = reports / arch / f'{profile}-{attempt}'
            record = json.loads((folder / 'result.json').read_bytes())
            require(record['architecture'] == arch and record['profile'] == profile and
                    record['physical'] == [width, height] and record['scale'] == scale, 'Result mismatch')
            files.extend(p for p in folder.iterdir() if p.is_file())
        lines.append(f'{width}x{height:<10} {width//scale}x{height//scale:<11} {scale}x      PASS               PASS')
    lines += ['', 'Each guest cold-booted confirmed slot B on a disposable disk and accepted graphical login.',
              'In native Settings, Shift+Tab and Tab reached all seven focus positions in the expected order.',
              'F10 maximized Settings to the logical desktop size. A second F10 restored its 800x680 window.',
              'QEMU screenshots matched the physical dimensions and showed the keyboard list in both states.',
              'After closing Settings, F12 System details reported 1.3.12 on B. All six guests shut down cleanly.',
              'Each full 1 GiB B partition matched the authenticated release inventory after testing.',
              '', 'The first wide run stopped in the host screenshot converter on both architectures.',
              'It expected a fixed 1024x768 frame. The revised helper checks the requested physical size.',
              'A synthetic check confirmed rejection of wrong dimensions, a truncated payload and a blank frame.',
              '', 'QEMU ran with two vCPUs and 1536 MiB RAM. Physical ARM64 testing remains pending.',
              'Beta admission is open.', '', 'Release-index SHA-256  ' + record['index_sha256']]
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
    parser.add_argument('--profile', choices=profiles)
    args = parser.parse_args()
    if args.arch == 'summarize':
        summarize(args.attempt)
    else:
        expected = session['authenticated_slot_b_digest'](args.arch)
        for profile in ([args.profile] if args.profile else profiles):
            check(args.arch, profile, args.attempt, expected)
