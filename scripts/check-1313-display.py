"""Check Settings scaling and keyboard focus on the signed ZunoOS desktop."""
import argparse
import json
import os
import re
from pathlib import Path
import runpy
import subprocess

scripts = Path(__file__).resolve().parent
files = runpy.run_path(str(scripts / 'check-1313-files.py'))
display = runpy.run_path(str(scripts / 'check-1312-r2-display.py'))
release, package, require, read, sha = (files[k] for k in ('release', 'package', 'require', 'read', 'sha'))
prior = files['prior']
profiles = display['profiles']
bulk = package.parent / 'ZunoOS-1313-r1-display'
reports = release['evidence'] / 'display-and-keyboard'


version = '1.3.13'


preference_profiles = {'save-layout': profiles['standard'], 'recall-layout': profiles['double']}


def layout_workflow(profile, scale):
    from test_desktop import chord
    start, target = (0, 2) if profile == 'save-layout' else (2, 0)

    def capture(ui, label):
        ui.snap(label)
        # Sparse text mode can skip the highlighted row. Read the complete list as a block.
        text = subprocess.check_output(['tesseract', str(ui.out / (label + '.png')), 'stdout', '--psm', '6'],
                                       stderr=subprocess.DEVNULL, text=True)
        (ui.out / (label + '-block.txt')).write_text(text)
        require(all(word in text.lower() for word in ('english', 'telugu', 'tamil')), 'Visible layout list')

    def workflow(ui):
        trace = ui.guest.log.read_text()
        require(f'logical=1024x768 scale={scale}' in trace and
                f'ZUNO_INPUT_READY selected={start} layouts=6' in trace, 'Layout or scale on cold boot')
        ui.event('role=settings width=800 height=680 maximized=0 activated=1', lambda: chord(ui.q, 'ctrl', '2'))
        # Settings allows one outstanding layout query. Let the activation
        # query finish before opening the pane and requiring a new reply.
        ui.guest.wait(f'ZUNO_INPUT_REPLY ok=1 selected={start} durable=1', timeout=20)
        ui.snap('general')
        ui.event('ZUNO_INPUT_SETTINGS_OPEN source=ui', lambda: ui.q.key('k'))
        ui.guest.wait(f'ZUNO_INPUT_REPLY ok=1 selected={start} durable=1', timeout=20)
        if start == 2:
            capture(ui, 'persisted')
        ui.event('ZUNO_M152_SETTINGS_FOCUS index=0', lambda: ui.q.key('home'))
        for i in range(1, target + 1):
            ui.event(f'ZUNO_M152_SETTINGS_FOCUS index={i}', lambda: ui.q.key('tab'))
        ui.event(f'ZUNO_INPUT_SELECTED id={target} saved=1', lambda: ui.q.key('ret'))
        ui.guest.wait(f'ZUNO_INPUT_REPLY ok=1 selected={target} durable=1', timeout=20)
        capture(ui, 'applied')
        ui.q.key('esc')
        ui.event('FOCUS_ENTER', lambda: ui.q.key('esc'))
        ui.event('SYSTEM_SNAPSHOT valid=1', lambda: ui.q.key('f12'))
        require(f'version={version} slot=B' in ui.guest.wait('\n').decode(), 'Layout guest identity')
        ui.q.key('esc')
    return workflow


def test(arch, preference=False, resume=False):
    index, cms = package / 'release-index.json', package / 'release-index.cms'
    clean = prior['retry']['clean']
    require(sha(index) == clean['index_pin'] and sha(cms) == clean['cms_pin'], 'Reviewed release')
    r = release['r']
    r['verify']['check_index_bytes'](r['openssl'], index.read_bytes(), cms.read_bytes(), release['trust'], release['enrollment'])
    document = read(index)
    require(document['version'] == version and document['candidate'] == release['candidate'], 'Signed candidate')
    inventory = package / 'inventory/source-inventory.json'
    require(sha(inventory) == document['source_inventory_sha256'], 'Authenticated inventory')
    spec = read(inventory)['architectures'][arch]
    parent = files['disks'] / arch / 'reopen.qcow2'
    source = read(files['reports'] / arch / 'result.json')
    require(source['index_sha256'] == sha(index) and source['slot'] == 'B'
            and source['architecture'] == arch and source['version'] == version
            and source['root_readback']['prefix_sha256'] == spec['root_sha256'], 'Native Files source')
    directory = bulk / arch
    directory.mkdir(parents=True, exist_ok=True)
    (reports / arch).mkdir(parents=True, exist_ok=True)
    tests = preference_profiles if preference else profiles
    if resume:
        saved = read(reports / arch / 'save-layout/result.json')
        require(saved['root_readback'] == source['root_readback'] and saved['index_sha256'] == sha(index)
                and saved['source'] == str(parent) and saved['profile'] == 'save-layout', 'Saved layout reference')
        parent = directory / 'save-layout.qcow2'
        require(parent.is_file() and not parent.stat().st_mode & 0o222, 'Frozen saved preference')
        tests = {'recall-layout': preference_profiles['recall-layout']}
    for profile, (width, height, scale) in tests.items():
        out = reports / arch / profile
        workflow = (layout_workflow(profile, scale) if preference else
                    display['settings_workflow'](out, width, height, scale, version))
        prior['session']['desktop']['exercise'](arch, 'desktop', profile, str(parent.with_suffix('')), 'reboot',
            location=(bulk, reports), workflow=workflow, expected_slot='B', expected_version=version,
            display_size=(width, height))
        trace = (out / 'boot.log').read_text()
        require(trace.count('GRUB_SELECT slot=') == 1 and 'HEALTH_FAILED' not in trace and
                'reboot: Power down' in trace, 'Boot and shutdown')
        if version == '1.3.16':
            overlay = directory / (profile + '.qcow2')
            info = json.loads(subprocess.check_output(['qemu-img', 'info', '--output=json', overlay]))
            require(Path(info['full-backing-filename']).resolve() == parent and not overlay.stat().st_mode & 0o222,
                    'Expected a frozen Files child')
            subprocess.run(['qemu-img', 'check', '-q', '-f', 'qcow2', overlay], check=True)
            require('GRUB_SELECT slot=B' in trace and f'HEALTHY slot=B version={version}' in trace and
                    'LOGIN_ACTIVE' in trace and not any(error in trace for error in
                    ('reboot: Restarting system', 'Kernel panic', 'Oops:', 'oom-kill', 'EXT4-fs error',
                     'SQUASHFS error', 'fsck exited with status code 8', 'INSTALL_WORKER_BEGIN')), 'Session health')
        root = prior['retry']['rollback']['trial']['hash_root'](directory / (profile + '.qcow2'), directory, spec['root_bytes'], 'B')
        require(root == source['root_readback'] and root['prefix_sha256'] == spec['root_sha256'], 'Installed slot B')
        release['write'](out / 'result.json', dict(architecture=arch, profile=profile, scanout=[width, height],
            logical=[width // scale, height // scale], scale=scale, version=version, slot='B',
            root_readback=root, index_sha256=sha(index), cms_sha256=sha(cms), source=str(parent)))
        if preference:
            parent = directory / (profile + '.qcow2')
        print(arch, profile, 'passed', flush=True)


def review_1316(lines, evidence):
    import struct
    clean = prior['retry']['clean']
    times = []
    health = {}
    for arch in release['arches']:
        original = read(files['reports'] / arch / 'result.json')
        for profile, (width, height, scale) in {**profiles, **preference_profiles}.items():
            out = reports / arch / profile
            record = read(out / 'result.json')
            expected_parent = (bulk / arch / 'save-layout.qcow2' if profile == 'recall-layout'
                               else files['disks'] / arch / 'reopen.qcow2')
            require(record['architecture'] == arch and record['version'] == version and record['slot'] == 'B'
                    and record['profile'] == profile and record['scale'] == scale and
                    record['index_sha256'] == clean['index_pin'] and record['cms_sha256'] == clean['cms_pin']
                    and record['root_readback'] == original['root_readback']
                    and Path(record['source']) == expected_parent, str(out))
            trace = (out / 'boot.log').read_text()
            match = re.search(r'\[\s*(\d+\.\d+)\].*?HEALTHY slot=B version=1\.3\.16 ', trace)
            require(match and f'logical={width//scale}x{height//scale} scale={scale}' in trace and
                    'version=1.3.16 slot=B' in trace, 'Guest identity and geometry')
            health[arch, profile] = float(match.group(1))
            times.append(f'{arch:8} {profile:16} {float(match.group(1)):.2f}')
            if profile in preference_profiles:
                start, end = (0, 2) if profile == 'save-layout' else (2, 0)
                markers = [f'ZUNO_INPUT_READY selected={start} layouts=6', 'LOGIN_ACTIVE',
                           'ZUNO_INPUT_SETTINGS_OPEN source=ui',
                           f'ZUNO_INPUT_REPLY ok=1 selected={start} durable=1',
                           f'ZUNO_INPUT_SELECTED id={end} saved=1',
                           f'ZUNO_INPUT_REPLY ok=1 selected={end} durable=1', 'reboot: Power down']
                offset = 0
                for marker in markers:
                    offset = trace.index(marker, offset) + len(marker)
                for label in (['persisted','applied'] if start else ['applied']):
                    block = (out / (label + '-block.txt')).read_text().lower()
                    require(all(w in block for w in ('english', 'telugu', 'tamil')), 'Layout OCR')
                    with (out / (label + '.png')).open('rb') as img:
                        header = img.read(24)
                    require(struct.unpack('>II',header[16:24]) == (width,height), 'Preference scanout')
                evidence.extend(p for p in out.iterdir() if p.is_file())
            else:
                normal = 'role=settings width=800 height=680 maximized=0 activated=1'
                maximized = f'role=settings width={width//scale} height={height//scale} maximized=1'
                start = trace.index(normal)
                mid = trace.index(maximized, start)
                end = trace.index(normal, mid)
                for window in (trace[start:mid], trace[mid:end], trace[end:]):
                    require(window.count('ZUNO_M152_SETTINGS_FOCUS index=') == 15, 'Focus events per window')
    stopped = reports / 'arm64/recall-layout-ocr-stop'
    if stopped.is_dir():
        require('telugu' not in (stopped / 'persisted.txt').read_text().lower()
                and 'telugu' in (stopped / 'persisted-block.txt').read_text().lower(),
                'Review stopped OCR attempt')
        evidence.extend(p for p in stopped.iterdir() if p.is_file())
        lines.extend(['', 'One extra ARM64 2× preference check stopped when sparse OCR missed the selected',
                      'Telugu row. Block OCR read that row in the same screenshot. The check was repeated',
                      'on a new child of the frozen 1× save disk. The stopped attempt is archived separately.'])
    early = reports / 'amd64/recall-layout-reply-stop'
    if early.is_dir():
        before, after = (early / 'boot.log').read_text().split('ZUNO_INPUT_SETTINGS_OPEN source=ui', 1)
        reply = 'ZUNO_INPUT_REPLY ok=1 selected=2 durable=1'
        require(reply in before and reply not in after, 'Check timing of layout query')
        evidence.extend(p for p in early.iterdir() if p.is_file())
        lines.extend(['', 'An extra x86-64 2× check timed out waiting for a second layout reply.',
                      'The durable Telugu reply preceded the pane opening. The harness now waits for',
                      'the activation reply and captures General settings before opening Keyboard.',
                      'A fresh overlay was used for the repeat. Both stopped attempts are excluded from pass counts.'])
    lines.extend(['', '13 December 2026', 'Public CMS SHA-256  ' + clean['cms_pin'], 'Seagate disks  ' + str(bulk),
                  '', 'Keyboard preference across scales',
                  'Each architecture used two additional linked cold boots. Settings saved Telugu at 1×.',
                  'The next boot at 2× loaded Telugu before login and reported it in Settings. The test',
                  'then restored English (US). The verified Files disks remained read-only.',
                  'Display scale was determined by the virtual output. The saved preference tested was the keyboard layout.',
                  '', 'Guest seconds to the slot B health marker', *times,
                  'These are guest log timestamps from overlapping QEMU runs and include disk unlock.',
                  'They are not controlled measurements of time to login or Settings launch.',
                  '', 'Scope and observations',
                  'Six display boots verified 270 focus events across 18 window states. Four additional',
                  'boots verified the language preference. All ten QCOW2 checks and B readbacks passed.',
                  'The keyboard test covers the six language rows and the General settings control.',
                  f"The first x86-64 standard boot reached health at {health['amd64','standard']:.2f} s before opening Settings.",
                  f"A second boot at the same resolution reached it at {health['amd64','save-layout']:.2f} s. The cause is undetermined.",
                  'The ARM64 wide run logged a shell exit warning during shutdown after session stop began.',
                  'It reached power-off. No signed system files changed.',
                  'Both standard boots logged a rejected AT-SPI listener query, a systemd BPF warning',
                  'and a virtual-monitor EDID warning. These also occurred in the earlier 1.3.14 standard logs.',
                  'Keyboard focus worked in these runs. Screen-reader compatibility is unverified.'])


def summarize():
    lines = [f'ZunoOS {version} | Settings scaling and keyboard focus', '',
             'QEMU guest     Display pixels     Logical pixels     Scale     Result']
    evidence = []
    for arch in release['arches']:
        for profile, (width, height, scale) in profiles.items():
            out = reports / arch / profile
            record = read(out / 'result.json')
            require((record['architecture'], record['profile'], record['version'], record['slot']) ==
                    (arch, profile, version, 'B') and record['scanout'] == [width, height] and
                    record['logical'] == [width // scale, height // scale], 'Profile record')
            if version in ('1.3.14', '1.3.16'):
                trace = (out / 'boot.log').read_text()
                focus_cycle = [0, 6, 5, 4, 3, 2, 1, 0, 1, 2, 3, 4, 5, 6, 0]
                indexes = [int(i) for i in re.findall(r'ZUNO_M152_SETTINGS_FOCUS index=(\d+)', trace)]
                require(indexes == focus_cycle * 3, 'Focus order in initial, maximized and restored Settings')
            lines.append(f'{arch:14} {width}x{height:<10} {width//scale}x{height//scale:<10} {scale}x        PASS')
            evidence.extend(p for p in out.iterdir() if p.is_file())
    scope = ' in the initial, maximized and restored windows' if version in ('1.3.14', '1.3.16') else ''
    lines += ['', f'On each display-profile boot, Settings accepted forward and reverse keyboard navigation across all seven controls{scope}.',
              'F10 maximized the window to the logical desktop size and restored it to 800x680 on the second press.',
              'Screenshots in both states matched the requested display size and showed Telugu and Tamil in the input list.',
              f'System details reported {version} on slot B. Each guest shut down cleanly. Each signed payload hash',
              'matched the authenticated inventory and each full B partition matched the prior verified readback.',
              '', 'Each guest had two vCPUs and 1536 MiB RAM. Physical ARM64 testing and Beta admission remain pending.',
              'Release index SHA-256  ' + record['index_sha256']]
    if version == '1.3.16':
        review_1316(lines, evidence)
    report = reports / 'Verified-results.txt'
    report.write_text('\n'.join(lines) + '\n')
    evidence.append(report)
    manifest = reports / 'Evidence-SHA256SUMS'
    manifest.write_text(''.join(f'{sha(p)}  {p.relative_to(reports)}\n' for p in sorted(evidence)))
    subprocess.run(['shasum', '-a', '256', '--quiet', '-c', manifest.name], cwd=reports, check=True)
    print(len(evidence), 'evidence files verified')


if __name__ == '__main__':
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('phase', choices=(*release['arches'], 'summarize'))
    parser.add_argument('--version', choices=('1.3.13', '1.3.14', '1.3.16'), default='1.3.13')
    parser.add_argument('--layout-persistence', action='store_true')
    parser.add_argument('--resume-recall', action='store_true')
    args = parser.parse_args()
    if args.resume_recall and not args.layout_persistence:
        parser.error('Resume is only for the second layout boot')
    if args.layout_persistence and (args.version != '1.3.16' or args.phase == 'summarize'):
        parser.error('Layout persistence needs a 1.3.16 guest')
    phase, version = args.phase, args.version
    if version in ('1.3.14', '1.3.16'):
        revision = version.replace('.', '')
        retry = prior['retry']
        clean, release, package, _, _ = retry['rollback'][f'clean_{revision}_paths']()
        prior = {**prior, 'retry': {**retry, 'clean': clean}}
        files = {**files, 'disks': package.parent / f'ZunoOS-{revision}-r1-files', 'reports': release['evidence'] / 'native-files'}
        reports = release['evidence'] / 'display-and-keyboard'
        bulk = package.parent / f'ZunoOS-{revision}-r1-display'
    if version == '1.3.16':
        require(not any(d.is_symlink() for d in (reports, bulk, files['reports'], files['disks'])), 'Storage paths')
        require(sha(files['reports'] / 'Evidence-SHA256SUMS') ==
                '82a2b5fadc586f84a3066788a7b2eb1ecb1725231169f7cdd1613529572641c0', 'Files receipt')
        subprocess.run(['shasum', '-a', '256', '--quiet', '-c', 'Evidence-SHA256SUMS'], cwd=files['reports'], check=True)
        if phase in release['arches']:
            for profile in (preference_profiles if args.layout_persistence else profiles):
                if args.resume_recall and profile == 'save-layout':
                    continue
                require(not (bulk / phase / (profile + '.qcow2')).exists() and
                        not (reports / phase / profile).exists(), 'Preserve prior attempt')
    if phase == 'summarize':
        summarize()
    else:
        test(phase, args.layout_persistence, args.resume_recall)
