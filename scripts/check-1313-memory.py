"""Verify native Files persistence under two fixed RAM limits on a signed slot B."""
import argparse
import hashlib
import tempfile
import json
import re
import os
from pathlib import Path
import runpy
import subprocess

scripts = Path(__file__).resolve().parent
hotplug = runpy.run_path(str(scripts / 'check-1313-hotplug.py'))
memory = runpy.run_path(str(scripts / 'check-1312-r2-memory.py'))
release, package, require, read, sha, prior = (
    hotplug[k] for k in ('release', 'package', 'require', 'read', 'sha', 'prior')
)
reports = release['evidence'] / 'bounded-memory'
bulk = package.parent / 'ZunoOS-1313-r1-memory'
version = '1.3.13'
pins = prior['retry']['clean']


def test(arch, audit_only=False):
    index, cms = package / 'release-index.json', package / 'release-index.cms'
    require(sha(index) == pins['index_pin'] and sha(cms) == pins['cms_pin'], 'Reviewed release')
    r = release['r']
    r['verify']['check_index_bytes'](r['openssl'], index.read_bytes(), cms.read_bytes(), release['trust'], release['enrollment'])
    inventory = package / 'inventory/source-inventory.json'
    document = read(index)
    require(document['version'] == version and document['candidate'] == release['candidate'], 'Signed candidate')
    require(sha(inventory) == document['source_inventory_sha256'], 'Authenticated inventory')
    source = read(hotplug['reports'] / arch / 'result.json')
    require(source['architecture'] == arch and source['slot'] == 'B' and source['version'] == version
            and source['index_sha256'] == sha(index) and source['cms_sha256'] == sha(cms)
            and source['root_readback']['prefix_sha256'] == read(inventory)['architectures'][arch]['root_sha256'],
            'Verified source guest')
    if audit_only:
        audit_notes(arch, document)
        return
    for mib in memory['sizes']:
        memory['run'](arch, mib, 1, source['root_readback']['partition_sha256'], version=version,
                      source=hotplug['bulk'] / arch / 'reopen', location=(bulk, reports), candidate=release)


def validate_case(arch, mib, record, check_disk=False):
    source = read(hotplug['reports'] / arch / 'result.json')
    require(record['slot_B_sha256'] == source['root_readback']['partition_sha256'], 'Partition reference')
    parent = hotplug['bulk'] / arch / 'reopen.qcow2'
    for step in ('save', 'reopen'):
        profile = record['qemu'][step]
        require(profile['memory']['base-memory'] == mib * 2**20 and
                not profile['memory'].get('plugged-memory') and profile['vcpus'] == 2, 'QEMU profile')
        label = f'{mib}-{step}-1'
        image = bulk / arch / (label + '.qcow2')
        require(not image.is_symlink() and not image.stat().st_mode & 0o222, 'Frozen overlay')
        if check_disk:
            info = json.loads(subprocess.check_output(['qemu-img', 'info', '--output=json', image]))
            require(Path(info['full-backing-filename']).resolve() == parent.resolve(), 'Overlay parent')
            subprocess.run(['qemu-img', 'check', '-q', '-f', 'qcow2', image], check=True)
        parent = image
        log = (reports / arch / label / 'boot.log').read_text()
        require(log.count('GRUB_SELECT slot=') == 1 and 'GRUB_SELECT slot=B' in log
                and 'HEALTHY slot=B version=1.3.16 ' in log and log.count('ZUNO_M8 LOGIN_ACTIVE') == 1
                and 'reboot: Power down' in log and not any(token in log.lower() for token in
                ('out of memory:', 'oom-kill:', 'kernel panic', 'oops:', 'session_logout', 'health_failed',
                 'ext4-fs error', 'squashfs error', 'reboot: restarting system', 'fsck exited with status code 8')),
                'Guest health ' + label)
        if 'Wayland disconnected' in log:
            before = log.split('Wayland disconnected', 1)[0]
            require(any('Stopping ' in line and 'zuno-session.service' in line for line in before.splitlines()),
                    'Unexpected compositor disconnect')
        machine = {'amd64':'x86_64', 'arm64':'aarch64'}[arch]
        observed = re.findall(r'SYSTEM_SNAPSHOT valid=1 arch=' + machine +
                              r' .*?version=1\.3\.16 slot=B .*?total=(\d+) available=(\d+)', log)
        samples = [record['memory'][step + suffix] for suffix in ('_start', '_end')]
        require([(int(t),int(a)) for t,a in observed] ==
                [(x['total_kib'], x['available_kib']) for x in samples], 'Memory sample mismatch')
        saves = re.findall(r'FILE_ACTION kind=5 ok=(\d+)', log)
        require(saves == (['1']*3 if step == 'save' else []), 'Three saves and no rewrites')
        if step == 'reopen':
            cursor = 0
            for name, text in memory['notes'].items():
                cursor = log.index(f'SEARCH bytes={len(name)} matches=1', cursor)
                cursor = log.index(f'DOCUMENT_OPEN bytes={len(text.encode())}', cursor)
    return parent


def verify_notes(raw, sizes=memory['sizes']):
    values = []
    for mib in sizes:
        for name, body in memory['notes'].items():
            digest = hashlib.sha256(body.encode()).hexdigest()
            values.append(f'{mib} {digest}  {name}')
    matches = re.findall(r'^(?:ZUNO_RESCUE# )?RAM_NOTE (.*)$', raw, re.M)
    require(matches == values and raw.count('STEP_RC=0') == 2 * len(sizes) and
            all(f'OPENED_{mib}' in raw for mib in sizes) and 'reboot: Power down' in raw,
            'Independent note hashes')


def audit_notes(arch, document):
    # Read the two powered-off test disks in a separate signed rescue guest.
    disks = {}
    for mib in memory['sizes']:
        record = read(reports / arch / f'{mib}-reopen-1/result.json')
        disks[mib] = validate_case(arch, mib, record, check_disk=True)
    read_notes(arch, document, package, disks, reports / arch / 'readback.log')
    print(arch, 'all six note hashes and four disk checks passed', flush=True)


def read_notes(arch, document, package, disks, out):
    # One or two read-only QCOW2 children, identified by serial before each mount.
    vm = prior['retry']['rollback']['trial']['support']
    require(not out.exists() and not out.is_symlink(), 'Keep previous audit')
    require(0 < len(disks) <= 2 and set(disks) <= set(memory['sizes']), 'Known memory profiles')
    extras = []
    for mib, disk in disks.items():
        require(disk.is_file() and not disk.is_symlink() and not disk.stat().st_mode & 0o222,
                'Expected a frozen disk for note readback')
        extras += vm['disk_args'](disk, 'qcow2', f'files-{mib}', True)
    rescue = package / 'media' / arch / 'managed-alpha-rescue.img'
    entry, = [r for r in document['artifacts'] if r['path'] == rescue.relative_to(package).as_posix()]
    require(sha(rescue) == entry['sha256'], 'Signed rescue')
    keys = read(scripts.parent / 'config/c2-credentials.local.json')[arch]
    with tempfile.TemporaryDirectory(dir=next(iter(disks.values())).parent) as temp:
        log = Path(temp) / 'readback.log'
        guest = vm['Guest'](arch, rescue, log, Path(temp), extras, readonly=True, prioritize_os_disk=True)
        try:
            vm['prompt'](guest)
            for dev, mib in zip(('vdb', 'vdc'), disks):
                vm['check'](guest, f'test "$(cat /sys/block/{dev}/serial)" = files-{mib}; '
                            f'test "$(blockdev --getro /dev/{dev})" = 1')
                guest.send('IFS= read -r key; printf %s "$key" | cryptsetup open --readonly '
                           f'--key-file - /dev/{dev}6 ramnotes && echo OPENED_{mib}; unset key')
                guest.send(keys['disk'])
                guest.wait(f'OPENED_{mib}',timeout=90)
                vm['check'](guest, 'mkdir -p /run/ramnotes; mount -o ro,noload /dev/mapper/ramnotes /run/ramnotes; '
                            'cd /run/ramnotes/zuno-user; for f in cedar.txt birch.txt pine.txt; do '
                            'test -f "$f"; test ! -L "$f"; '
                            f'printf "RAM_NOTE {mib} "; sha256sum "$f"; done; '
                            'cd /; umount /run/ramnotes; cryptsetup close ramnotes')
            guest.shutdown('poweroff -f')
        finally:
            guest.close()
        runpy.run_path(str(scripts / 'run-rc2-signed.py'))['credentials_absent'](log, keys)
        verify_notes(log.read_text(), disks)
        out.write_bytes(log.read_bytes())


def summarize():
    lines = [f'ZunoOS {version} | Native Files at fixed guest RAM limits', '',
             'Architecture    Assigned MiB    Sampled MemAvailable (MiB)    Reopened']
    timing = []
    warnings = set()
    observations = []
    for arch in release['arches']:
        if version == '1.3.16':
            audit = (reports / arch / 'readback.log').read_text()
            verify_notes(audit)
            if 'fsck exited with status code 8' in audit:
                require('fsck.ext4: Operation not permitted while trying to open /dev/vda3' in audit,
                        'Unexplained rescue fsck warning')
                observations.append(arch + ' rescue logged fsck exit 8 on its read-only vda3. Note checks used vdb6 and vdc6.')
            if 'error: terminal' in audit:
                observations.append(arch + ' rescue logged serial console warnings before reaching its prompt.')
        totals = []
        for mib in memory['sizes']:
            reopened = reports / arch / f'{mib}-reopen-1'
            record = read(reopened / 'result.json')
            require(record['arch'] == arch and record['version'] == version and record['ram_mib'] == mib
                    and record['index_sha256'] == pins['index_pin']
                    and len(record['memory']) == 4 and len(record['save_ack_seconds']) == 3, 'Complete case')
            if version == '1.3.16':
                validate_case(arch, mib, record)
                for action in ('save', 'reopen'):
                    log = (reports / arch / f'{mib}-{action}-1/boot.log').read_text()
                    if 'Wayland disconnected' in log:
                        warnings.add(f'{arch} {mib} MiB {action} logged a Wayland disconnect during session shutdown.')
                    if 'bpf-restrict-fs: Failed' in log:
                        warnings.add('The desktop logs include a systemd BPF loading warning.')
                    if 'EDID for the following head fails conformity' in log:
                        warnings.add('The virtual screen logged an EDID conformance warning.')
                timings = '   '.join(f'{val:.3f}' for val in record['save_ack_seconds'])
                timing.append(f'{arch:14}  {mib:4}            {timings}')
            for filename, body in memory['notes'].items():
                require(body in (reopened / filename).read_text().splitlines(), f'{arch} {mib} MiB {filename} preview')
            totals.append(record['memory']['reopen_start']['total_kib'])
            samples = [sample['available_kib'] / 1024 for sample in record['memory'].values()]
            lines.append(f"{arch:14}  {mib:4}            {min(samples):.1f}–{max(samples):.1f}                    3 of 3")
        require(totals[1] > 448 * 1024 >= totals[0], 'Guest must report two distinct memory profiles')
    lines += ['', 'Both RAM profiles started from separate overlays of the same verified slot B disk for each architecture.',
              'Each guest saved three notes in Files and shut down. A fresh QEMU process booted at the same RAM limit.',
              'Files found each note by name. The opened byte count and visible text matched the expected contents.', '']
    lines += [f'{filename} — {body}' for filename, body in memory['notes'].items()]
    lines += ['', 'Four guest snapshots per case sampled available memory before and after saving and reopening.',
              'All eight boots reached healthy slot B. The boot logs showed no kernel OOM kill or session restart.',
              'Each final slot B partition matched the full readback of the verified source guest.',
              'Coverage is the three-note workload at fixed RAM limits. Physical ARM64 testing remains pending.',
              'Release index SHA-256  ' + record['index_sha256']]
    if version == '1.3.16':
        lines.extend(['', '14 December 2026 • Signed Managed Alpha • QEMU', 'CMS SHA-256  ' + pins['cms_pin'],
                      'Test disks  ' + str(bulk), '',
                      'QEMU confirmed two vCPUs and the requested memory on every desktop boot.',
                      'MemAvailable is guest-wide headroom at each sample. No sustained pressure was applied.',
                      'All eight QCOW2 overlays passed consistency and parent checks.',
                      'Two additional signed rescue boots verified all twelve file hashes on the powered-off',
                      'read-only data disks. Journal replay was disabled. The expected SHA-256 values follow.'])
        for name, body in memory['notes'].items():
            lines.append(hashlib.sha256(body.encode()).hexdigest() + '  ' + name)
        lines += ['', 'Host seconds from Save command to guest acknowledgment, including QEMU and polling overhead',
                  'Architecture    Assigned MiB    Cedar   Birch   Pine', *timing,
                  'The architectures ran concurrently. Timings are observations for this workload.', '',
                  *sorted(warnings), *observations]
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
    parser.add_argument('--audit-notes', action='store_true')
    args = parser.parse_args()
    if args.audit_notes and (args.version != '1.3.16' or args.phase == 'summarize'):
        parser.error('Use --audit-notes with one 1.3.16 architecture')
    phase, version = args.phase, args.version
    if version in ('1.3.14', '1.3.16'):
        revision = version.replace('.', '')
        pins, release, package, _, _ = prior['retry']['rollback'][f'clean_{revision}_paths']()
        hotplug = {**hotplug, 'bulk': package.parent / f'ZunoOS-{revision}-r1-hotplug',
                   'reports': release['evidence'] / 'usb-input-hotplug'}
        bulk = package.parent / f'ZunoOS-{revision}-r1-memory'
        reports = release['evidence'] / 'bounded-memory'
    if version == '1.3.16':
        require(not any(d.is_symlink() for d in (bulk, reports, hotplug['bulk'], hotplug['reports'])), 'Gate paths')
        require(sha(hotplug['reports'] / 'Evidence-SHA256SUMS') ==
                '7384ac4ee177d6fdf43e870a352238c78099a312931995525c8d75791ab758ff', 'Hotplug evidence')
        subprocess.run(['shasum','-a','256','--quiet','-c','Evidence-SHA256SUMS'], cwd=hotplug['reports'], check=True)
        if phase != 'summarize':
            require(all(p.exists() == args.audit_notes and not p.is_symlink() for p in (bulk / phase, reports / phase)),
                    'Preserve earlier test disks and evidence')
            base = hotplug['bulk'] / phase / 'reopen.qcow2'
            require(base.is_file() and not base.is_symlink() and not base.stat().st_mode & 0o222, 'Frozen source')
    if phase == 'summarize':
        summarize()
    else:
        test(phase, args.audit_notes)
