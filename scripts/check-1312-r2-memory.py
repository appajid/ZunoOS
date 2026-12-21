"""Compare the same signed desktop and file workload at two fixed QEMU RAM sizes."""
import argparse
import json
import os
from pathlib import Path
import re
import runpy
import statistics
import subprocess
import time

from test_desktop import chord

scripts = Path(__file__).resolve().parent
session = runpy.run_path(str(scripts / 'check-1312-r2-session.py'))
release, require = session['release'], session['require']
bulk = release['package'].parent / 'ZunoOS-1312-r2-memory'
reports = release['evidence'] / 'bounded-memory'
sizes = (448, 1024)
notes = {'cedar.txt': 'Cedar by the river', 'birch.txt': 'Birch in the valley', 'pine.txt': 'Pine on the hill'}


def snapshot(ui, version='1.3.12'):
    ui.event('SYSTEM_SNAPSHOT valid=1', lambda: ui.q.key('f12'))
    line = ui.guest.wait('\n').decode()
    match = re.search(rf'version={re.escape(version)} slot=B .*total=(\d+) available=(\d+)', line)
    require(match is not None, 'Slot B memory snapshot')
    ui.event('SYSTEM_RETURN page=', lambda: ui.q.key('esc'))
    total, available = map(int, match.groups())
    return dict(total_kib=total, available_kib=available)


def save(ui):
    times = []
    for filename, content in notes.items():
        chord(ui.q, 'ctrl', 'n')
        ui.type_text(filename)
        ui.q.key('tab')
        ui.type_text(content)
        start = time.monotonic()
        ui.event('FILE_ACTION kind=5 ok=1', lambda: chord(ui.q, 'ctrl', 's'))
        times.append(round(time.monotonic() - start, 3))
    ui.q.key('esc')
    ui.q.key('esc')
    return times


def reopen(ui):
    for filename, content in notes.items():
        chord(ui.q, 'ctrl', 'f')
        ui.q.key('esc')
        chord(ui.q, 'ctrl', 'f')
        ui.event(f'SEARCH bytes={len(filename)} matches=1', lambda: ui.type_text(filename))
        ui.q.key('ret')
        ui.event(f'DOCUMENT_OPEN bytes={len(content)}', lambda: ui.q.key('ret'))
        require(content in ' '.join(ui.snap(filename[:-4]).split()), 'Reopened text mismatch')
    ui.q.key('esc')


def run(arch, mib, attempt, expected, *, version='1.3.12', source=None, location=None, candidate=None):
    disk_root, report_root = location or (bulk, reports)
    candidate = candidate or release
    directory = disk_root / arch
    directory.mkdir(parents=True, exist_ok=True)
    (report_root / arch).mkdir(parents=True, exist_ok=True)
    parent = str(source or session['bulk'] / arch / 'session-1')
    result = dict(arch=arch, ram_mib=mib, memory={}, version=version, index_sha256=candidate['sha'](candidate['package'] / 'release-index.json'))
    for action in (save, reopen):
        label = f'{mib}-{action.__name__}-{attempt}'
        folder = report_root / arch / label

        def workflow(ui):
            if version == '1.3.16':
                info = ui.q.execute('query-memory-size-summary')
                cpus = len(ui.q.execute('query-cpus-fast'))
                require(info['base-memory'] == mib * 2**20 and not info.get('plugged-memory') and cpus == 2,
                        'QEMU RAM and CPU configuration')
                result.setdefault('qemu', {})[action.__name__] = dict(memory=info, vcpus=cpus)
            result['memory'][action.__name__ + '_start'] = snapshot(ui, version)
            ui.event('PAGE id=1', lambda: chord(ui.q, 'ctrl', '1'))
            timings = action(ui)
            if timings is not None:
                result['save_ack_seconds'] = timings
            result['memory'][action.__name__ + '_end'] = snapshot(ui, version)

        session['desktop']['exercise'](arch, 'desktop', label, parent, 'reboot', location=(disk_root, report_root),
                                      workflow=workflow, expected_slot='B', expected_version=version, memory_mib=mib)
        trace = (folder / 'boot.log').read_text().lower()
        require('reboot: power down' in trace and trace.count('grub_select slot=') == 1 and trace.count('zuno_m8 login_active') == 1 and
                not any(s in trace for s in ('health_failed', 'out of memory: killed process', 'oom-kill:',
                                             'kernel panic', 'session_logout')), 'Boot or session interruption')
        parent = label
    for sample in result['memory'].values():
        require(0 < sample['available_kib'] <= sample['total_kib'] <= mib*1024, 'Guest memory bounds')
    root = session['retry']['rollback']['trial']['hash_root'](directory / (parent + '.qcow2'), directory, 0, 'B')
    require(root['bytes'] == 2**30 and root['partition_sha256'] == expected, 'Signed partition readback')
    result['slot_B_sha256'] = expected
    (folder / 'result.json').write_text(json.dumps(result, indent=2)+'\n')
    print(arch, mib, 'MiB passed save, cold reopen and slot readback', flush=True)


def summarize(attempt):
    files = []
    lines = ['8 December 2026 • Signed ZunoOS 1.3.12 revision 2', 'Native Files at fixed guest RAM limits', '',
             'Architecture  Assigned RAM  Sampled MemAvailable (MiB)  Save acknowledgement: median / max (s)']
    for arch in release['arches']:
        availability = []
        for mib in sizes:
            for phase in ('save', 'reopen'):
                folder = reports / arch / f'{mib}-{phase}-{attempt}'
                files.extend(p for p in folder.iterdir() if p.is_file())
            result = json.loads((folder / 'result.json').read_bytes())
            require(result['arch'] == arch and result['ram_mib'] == mib, 'Case receipt')
            samples = [v['available_kib']/1024 for v in result['memory'].values()]
            availability.append(samples)
            times = result['save_ack_seconds']
            lines.append(f'{arch:<13} {mib:4} MiB      {min(samples):6.1f}–{max(samples):.1f}                  '
                         f'{statistics.median(times):.3f} / {max(times):.3f}')
        require(max(availability[0]) < min(availability[1]), 'Profiles must show distinct available memory')
    lines += ['', 'Each case began on a separate child of the same frozen slot B desktop for its architecture.',
              'Each ran with two vCPUs, 1024x768 graphics and no network. Files created and saved three distinct',
              'notes. After orderly shutdown, a new QEMU process booted the same installation at the same RAM',
              'size. Files found each note and its preview matched the expected text and length. All eight',
              'boots reached the healthy signed desktop. The logs contained no kernel OOM kill or session',
              'restart during the exercises. Each final 1 GiB B partition matched its signed inventory digest.',
              '', 'Four System details snapshots per case sampled guest MemAvailable before and after each',
              'workflow. Timings cover the host key command through the guest save acknowledgement, including',
              'QEMU and polling overhead. The two architectures ran concurrently. These are functional checks',
              'and timing observations for Files, with no sustained allocation stress or minimum OS RAM claim.',
              'Physical ARM64 testing remains pending. Beta admission is open.',
              '', 'Release-index SHA-256  ' + result['index_sha256']]
    report = reports / 'Verified-results.txt'
    report.write_text('\n'.join(lines)+'\n')
    files.append(report)
    manifest = reports / 'Evidence-SHA256SUMS'
    manifest.write_text(''.join(f"{release['sha'](p)}  {p.relative_to(reports)}\n" for p in sorted(files)))
    subprocess.run(['shasum','-a','256','--quiet','-c',manifest.name], cwd=reports, check=True)
    print('\n'.join(lines[3:8]), flush=True)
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
        root_hash = session['authenticated_slot_b_digest'](args.arch)
        for size in sizes:
            run(args.arch, size, args.attempt, root_hash)
