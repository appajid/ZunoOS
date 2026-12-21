"""Verify creation and cold-boot persistence of the five signed 1.3.13 dpkg backups."""
import argparse
import os
from pathlib import Path
import runpy
import subprocess

scripts = Path(__file__).resolve().parent
previous = runpy.run_path(str(scripts / 'check-1313-interrupted-save.py'))
backups = runpy.run_path(str(scripts / 'check-signed-1313-backups.py'))
boots, release, read, require = (previous[k] for k in ('boots', 'release', 'read', 'require'))
gate = backups['gate']
bulk = boots['package'].parent / 'ZunoOS-1313-r1-dpkg-backup'
reports = release['evidence'] / 'dpkg-backup'


def test(arch):
    reference, length = boots['verified_source'](arch)
    require(read(previous['reports'] / arch / 'confirm-1/result.json')['root_readback'] == reference,
            'Authenticated interrupted-save guest')
    directory = bulk / arch
    folder = reports / arch
    directory.mkdir(parents=True, exist_ok=True)
    folder.mkdir(parents=True, exist_ok=True)
    gate['pressure']['prepare'](arch, directory, folder / 'fixture',
                                previous['bulk'] / arch / 'confirm-1.qcow2', release)

    def generate(ui):
        # Start with an empty backup destination only in this disposable guest.
        backups['check'](ui.guest, 'systemctl stop dpkg-db-backup.timer && systemctl stop dpkg-db-backup.service && '
            'test ! -e /state/dpkg-backups.pre-gate && mv /state/dpkg-backups /state/dpkg-backups.pre-gate && '
            'systemd-tmpfiles --create zuno-dpkg-backup.conf && test -d /state/dpkg-backups && '
            'test -z "$(ls -A /state/dpkg-backups)" && systemctl start dpkg-db-backup.service && '
            'systemctl start dpkg-db-backup.timer')
        original = backups['snapshot'](ui, 'created')
        gate['verify_backup'](ui)
        require(backups['snapshot'](ui, 'after-repeat') == original, 'Repeated run changed backups')

    def verify(ui):
        require(backups['snapshot'](ui, 'after-cold-boot') == read(folder / 'generate/created.json'),
                'Backup hashes or metadata changed across cold boot')
        gate['verify_backup'](ui)
        require(backups['snapshot'](ui, 'after-service') == read(folder / 'generate/created.json'),
                'Service rerun changed recovered backups')

    def ordinary(ui):
        backups['identity'](ui, '1.3.13', 'B')
        ui.q.key('esc')

    parent = 'fixture'
    for phase, setup, workflow in [('generate', gate['console'], generate),
                                   ('cold', gate['pressure']['restore_boot'], verify),
                                   ('ordinary', None, ordinary)]:
        gate['session']['desktop']['exercise'](arch, 'desktop', phase, parent, 'reboot', location=(bulk, reports),
            expected_slot='B', expected_version='1.3.13', memory_mib=1024, qa_serial_setup=setup, workflow=workflow)
        trace = (folder / phase / 'boot.log').read_text()
        require(trace.count('GRUB_SELECT slot=') == 1 and 'HEALTH_FAILED' not in trace and
                'reboot: Power down' in trace and 'Failed to start dpkg-db-backup' not in trace, 'Boot or service failure')
        if phase == 'ordinary':
            require('systemd.debug_shell=' not in trace, 'Ordinary boot')
        parent = phase
        print(arch, phase, 'passed', flush=True)
    root = boots['prior']['retry']['rollback']['trial']['hash_root'](directory / 'ordinary.qcow2', directory, length, 'B')
    require(root == reference, 'Final signed payload and slot B')
    release['write'](folder / 'result.json', dict(architecture=arch, version='1.3.13', slot='B',
        files=read(folder / 'cold/after-cold-boot.json'), root_readback=root))


def summarize():
    lines = ['ZunoOS Managed Alpha 1.3.13 | Debian package database backup', '',
             'A disposable guest per architecture started the installed backup service with an empty backup directory.',
             'The original backup directory was set aside in its private overlay. The installed tmpfiles rule',
             'created the directory on encrypted state, owned by root with permissions 0700. The daily timer was active.',
             'Four dpkg files matched their live inputs or the expected empty placeholders. The alternatives archive',
             'matched the live alternatives tree and contained the same entry names.', '']
    for arch in release['arches']:
        result = read(reports / arch / 'result.json')
        require(result['version'] == '1.3.13' and set(result['files']) == set(backups['files']), 'Five backups')
        lines.append(arch + ' QEMU — PASS, five backups survived cold boot')
        lines += [f"{name}  {result['files'][name]['sha256']}" for name in backups['files']]
        lines.append('')
    lines += ['Both guests retained the same hashes, sizes, inodes, modification and change times, owners, groups',
              'and file modes on a repeat run and a separate cold boot. Both service checks returned success.',
              'A final ordinary boot reached the signed desktop on B. The installed payload and complete B partition',
              'matched their verified references. The checks used two vCPUs and 1 GiB RAM per guest.',
              'Physical ARM64 testing remains pending.']
    (reports / 'Verified-results.txt').write_text('\n'.join(lines) + '\n')
    manifest = reports / 'Evidence-SHA256SUMS'
    evidence = sorted(p for p in reports.rglob('*') if p.is_file() and p != manifest)
    manifest.write_text(''.join(f"{release['sha'](p)}  {p.relative_to(reports)}\n" for p in evidence))
    subprocess.run(['shasum', '-a', '256', '--quiet', '-c', manifest.name], cwd=reports, check=True)
    print(len(evidence), 'evidence files verified')


if __name__ == '__main__':
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('phase', choices=(*release['arches'], 'summarize'))
    phase = parser.parse_args().phase
    if phase == 'summarize':
        summarize()
    else:
        test(phase)
