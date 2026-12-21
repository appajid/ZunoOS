"""Exercise Files during sustained memory reclaim on a signed slot B."""
import argparse
import hashlib
import json
import re
import subprocess
import os
from pathlib import Path
import runpy

scripts = Path(__file__).resolve().parent
hotplug = runpy.run_path(str(scripts / 'check-1313-hotplug.py'))
pressure = runpy.run_path(str(scripts / 'check-1312-r2-pressure.py'))
release, package, require, read, sha, prior = (
    hotplug[key] for key in ('release', 'package', 'require', 'read', 'sha', 'prior')
)
bulk = package.parent / 'ZunoOS-1313-r1-pressure'
reports = release['evidence'] / 'sustained-memory-pressure'
pins = prior['retry']['clean']


def test(arch, attempt, version, audit_only=False):
    index, cms = package / 'release-index.json', package / 'release-index.cms'
    require(sha(index) == pins['index_pin'] and sha(cms) == pins['cms_pin'], 'Reviewed release')
    r = release['r']
    r['verify']['check_index_bytes'](r['openssl'], index.read_bytes(), cms.read_bytes(),
                                     release['trust'], release['enrollment'])
    inventory = package / 'inventory/source-inventory.json'
    document = read(index)
    require(document['version'] == version and document['candidate'] == release['candidate'], 'Signed candidate')
    require(sha(inventory) == document['source_inventory_sha256'], 'Authenticated inventory')
    source = read(hotplug['reports'] / arch / 'result.json')
    require(source['architecture'] == arch and source['version'] == version and source['slot'] == 'B'
            and source['index_sha256'] == sha(index) and source['cms_sha256'] == sha(cms)
            and source['root_readback']['prefix_sha256'] == read(inventory)['architectures'][arch]['root_sha256'],
            'Verified source guest')
    if audit_only:
        check_overlays(arch, attempt, source)
        observer = runpy.run_path(str(scripts / 'check-1313-memory.py'))
        final = bulk / arch / f'reopen-{attempt}.qcow2'
        observer['read_notes'](arch, document, package, {1024:final},
                               reports / arch / f'reopen-{attempt}' / 'readback.log')
        print(arch, 'cold disk note checksums verified', flush=True)
        return
    pressure['run'](arch, attempt, version=version, candidate=release, location=(bulk, reports),
                    source=hotplug['bulk'] / arch / 'reopen.qcow2', signed=source['root_readback']['partition_sha256'])


def check_overlays(arch, attempt, source):
    parent = hotplug['bulk'] / arch / 'reopen.qcow2'
    record = read(reports / arch / f'reopen-{attempt}' / 'result.json')
    require(record['slot_B_sha256'] == source['root_readback']['partition_sha256'] and
            record['index_sha256'] == pins['index_pin'], 'Final signed slot B identity')
    for phase in ('fixture', 'load', 'reopen'):
        path = bulk / arch / f'{phase}-{attempt}.qcow2'
        info = json.loads(subprocess.check_output(['qemu-img','info','--output=json',path]))
        require(not path.is_symlink() and not path.stat().st_mode & 0o222 and
                Path(info['full-backing-filename']).resolve() == parent.resolve(), 'Frozen overlay chain')
        subprocess.run(['qemu-img', 'check', '-q', '-f', 'qcow2', path], check=True)
        parent = path


def review_pressure(arch, attempt, observer):
    from PIL import Image

    source = read(hotplug['reports'] / arch / 'result.json')
    check_overlays(arch, attempt, source)
    base = reports / arch
    load = base / f'load-{attempt}'
    reopen = base / f'reopen-{attempt}'
    record = read(load / 'pressure.json')
    trace = (load / 'boot.log').read_text()
    cold = (reopen / 'boot.log').read_text()
    audit = (reopen / 'readback.log').read_text()
    observer['verify_notes'](audit, [1024])
    for folder, log in ((load, trace), (reopen, cold)):
        profile = read(folder/'profile.json')
        require(profile['vcpus'] == 2 and profile['memory']['base-memory'] == 2**30 and
                not profile['memory'].get('plugged-memory'), 'Confirmed QEMU memory and CPUs')
        require('HEALTHY slot=B version=1.3.16 ' in log and 'reboot: Power down' in log
                and log.count('GRUB_SELECT slot=') == 1 and log.count('ZUNO_M8 LOGIN_ACTIVE') == 1
                and not any(m in log.lower() for m in ('kernel panic', 'oom-kill:', 'out of memory:',
                    'session_logout', 'oops:', 'ext4-fs error', 'squashfs error', 'health_failed')),
                'Healthy and uninterrupted desktop')
    require('original-retention.cfg: OK' in trace and 'systemd.debug_shell=' not in cold
            and 'debug-shell.service' not in cold, 'Ordinary cold boot')
    samples = [(float(t), int(avail), int(scans), int(kills)) for t,avail,scans,kills in
               re.findall(r'(?m)^SAMPLE ([\d.]+) (\d+) (\d+) (\d+)\s*$', trace)]
    require(len(samples) == record['samples'] and samples[-1][0]-samples[0][0] >= 180
            and all(0 < a <= 320*1024 and k == 0 for _,a,_,k in samples), 'Sampling and OOM checks')
    changes = []
    for start in (0, 60, 120):
        scans = [s for t,_,s,_ in samples if start <= t-samples[0][0] < start+60]
        require(len(scans) >= 10 and scans[-1] > scans[0], 'Reclaim in each minute')
        changes.append(scans[-1] - scans[0])
    notes = pressure['memory']['notes']
    require([row['file'] for row in record['timings']] == list(notes)
            and all(0 < row[k] <= 2 for row in record['timings'] for k in ('save_s','open_s')),
            'Save and open responses')
    require(trace.count('FILE_ACTION kind=5 ok=1') == 3 and 'FILE_ACTION kind=5' not in cold,
            'Three saves under pressure, no save on reopen')
    for text in (trace, cold):
        cursor = 0
        for name, body in notes.items():
            cursor = text.index(f'SEARCH bytes={len(name)} matches=1', cursor)
            cursor = text.index(f'DOCUMENT_OPEN bytes={len(body.encode())}', cursor)
    def preview(path):
        with Image.open(path) as image:
            require(image.size == (1024,768), 'Screenshot dimensions')
            return image.convert('RGB').crop((288,215,980,250)).tobytes()
    for name in notes:
        png = Path(name).with_suffix('.png').name
        require(name + ': OK' in trace and preview(load / ('pressure-' + png)) == preview(reopen / png),
                'Stored checksum and rendered line for ' + name)
    lines = [f'{arch} pages scanned within each minute  ' + ', '.join(map(str,changes))]
    if 'bpf-restrict-fs: Failed' in trace and 'EDID for the following head fails' in trace:
        lines.append(arch + ' logged the existing systemd BPF and virtual display EDID warnings.')
    for name, text in [('pressure',trace), ('cold boot',cold)]:
        if 'Wayland disconnected' in text:
            earlier = text.split('Wayland disconnected', 1)[0]
            require(any('Stopping ' in line and 'zuno-session.service' in line for line in earlier.splitlines()),
                    'Unexpected display disconnect')
            lines.append(f'{arch} {name} logged a Wayland disconnect after session shutdown began.')
    if 'fsck exited with status code 8' in audit:
        require('fsck.ext4: Operation not permitted while trying to open /dev/vda3' in audit, 'Rescue fsck')
        lines.append(arch + ' rescue logged fsck exit 8 on its own read-only vda3. Notes were read from vdb6.')
    if 'error: terminal' in audit:
        lines.append(arch + ' rescue logged serial console warnings before the rescue prompt.')
    return lines


if __name__ == '__main__':
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('phase', choices=(*release['arches'], 'summarize'))
    parser.add_argument('attempt', type=int, default=1, nargs='?')
    parser.add_argument('--version', choices=('1.3.13', '1.3.14', '1.3.16'), default='1.3.13')
    parser.add_argument('--audit-notes', action='store_true')
    args = parser.parse_args()
    if args.audit_notes and (args.phase == 'summarize' or args.version != '1.3.16'):
        parser.error('Readback needs one 1.3.16 architecture')
    date = '9 December 2026'
    if args.version in ('1.3.14', '1.3.16'):
        revision = args.version.replace('.', '')
        pins, release, package, _, _ = prior['retry']['rollback'][f'clean_{revision}_paths']()
        hotplug = {**hotplug, 'bulk': package.parent / f'ZunoOS-{revision}-r1-hotplug',
                   'reports': release['evidence'] / 'usb-input-hotplug'}
        bulk = package.parent / f'ZunoOS-{revision}-r1-pressure'
        reports = release['evidence'] / 'sustained-memory-pressure'
        date = '12 December 2026'
    if args.version == '1.3.16':
        date = '15 December 2026'
        require(args.attempt > 0 and not any(d.is_symlink() for d in
                (bulk, reports, hotplug['reports'], hotplug['bulk'])), 'Attempt and storage paths')
        require(sha(hotplug['reports'] / 'Evidence-SHA256SUMS') ==
                '7384ac4ee177d6fdf43e870a352238c78099a312931995525c8d75791ab758ff', 'Hotplug receipt')
        subprocess.run(['shasum','-a','256','--quiet','-c','Evidence-SHA256SUMS'], cwd=hotplug['reports'], check=True)
        if args.phase != 'summarize':
            for root in (bulk, reports):
                require(not (root / args.phase).is_symlink(), 'Architecture directory')
                for step in ('fixture','load','reopen'):
                    target = root / args.phase / (f'{step}-{args.attempt}' + ('.qcow2' if root == bulk else ''))
                    require(target.exists() == args.audit_notes and not target.is_symlink(), 'Keep previous attempt')
    if args.phase == 'summarize':
        details = []
        if args.version == '1.3.16':
            observer = runpy.run_path(str(scripts / 'check-1313-memory.py'))
            details += ['', 'Independent checks', 'Release CMS SHA-256  ' + pins['cms_pin'], 'Test disks  ' + str(bulk),
                        'The test ran on isolated Seagate overlays, with reports stored on Macintosh HD2.',
                        'Both profiles confirmed 1 GiB and two vCPUs at load and cold boot.',
                        'All six QCOW2 overlays passed consistency and backing checks.',
                        'Each preview line matched pixel for pixel across boots. Signed rescue verified each',
                        'file by SHA-256 on the cold-boot disk mounted read-only with journal replay disabled.']
            details += [hashlib.sha256(v.encode()).hexdigest() + '  ' + k for k,v in pressure['memory']['notes'].items()]
            for arch in release['arches']:
                details += review_pressure(arch, args.attempt, observer)
        pressure['summarize'](args.attempt, reports=reports, version=args.version, label=args.version,
                              date=date, details=details)
    else:
        test(args.phase, args.attempt, args.version, args.audit_notes)
