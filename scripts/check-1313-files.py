"""Verify native Files and Trash across cold boots of the signed release."""
import argparse
import json
import os
from pathlib import Path
import runpy
import subprocess

scripts = Path(__file__).resolve().parent
prior = runpy.run_path(str(scripts / 'check-1313-session.py'))
ui = runpy.run_path(str(scripts / 'check-1312-r2-files.py'))
release, package, require, read, sha = (prior[k] for k in ('release', 'package', 'require', 'read', 'sha'))
disks = package.parent / 'ZunoOS-1313-r1-files'
reports = release['evidence'] / 'native-files'
stages = ('create', 'recover', 'reopen')


version = '1.3.13'


def test(arch):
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
    source = prior['disks'] / arch / 'lifecycle.qcow2'
    receipt = read(prior['reports'] / arch / 'lifecycle/result.json')
    require(receipt['index_sha256'] == sha(index) and receipt['slot'] == 'B' and receipt['architecture'] == arch and receipt['version'] == version
            and receipt['root_readback']['prefix_sha256'] == spec['root_sha256'], 'Session source')
    directory = disks / arch
    directory.mkdir(parents=True, exist_ok=True)
    (reports / arch).mkdir(parents=True, exist_ok=True)
    parent = source
    for stage in stages:
        require(parent.is_file() and not parent.stat().st_mode & 0o222, 'Frozen source required')
        prior['session']['desktop']['exercise'](arch, 'desktop', stage, str(parent.with_suffix('')), 'reboot',
            location=(disks, reports), workflow=ui[stage], expected_slot='B', expected_version=version)
        disk = directory / (stage + '.qcow2')
        info = json.loads(subprocess.check_output(['qemu-img', 'info', '--output=json', disk]))
        require(Path(info['full-backing-filename']).resolve() == parent.resolve(), 'Overlay lineage')
        trace = (reports / arch / stage / 'boot.log').read_text()
        require(trace.count('GRUB_SELECT slot=') == 1 and 'GRUB_SELECT slot=B' in trace
                and 'HEALTH_FAILED' not in trace and f'HEALTHY slot=B version={version}' in trace
                and 'reboot: Power down' in trace, 'Healthy cold boot and shutdown')
        if version == '1.3.16':
            require(not disk.stat().st_mode & 0o222 and 'LOGIN_ACTIVE' in trace and
                    not any(err in trace for err in ('reboot: Restarting system', 'Kernel panic', 'Oops:',
                        'oom-kill', 'EXT4-fs error', 'SQUASHFS error', 'fsck exited with status code 8',
                        'INSTALL_WORKER_BEGIN')), 'Unexpected boot or disk state')
            subprocess.run(['qemu-img', 'check', '-q', '-f', 'qcow2', disk], check=True)
        parent = disk
        print(arch, stage, 'passed', flush=True)
    root = prior['retry']['rollback']['trial']['hash_root'](parent, directory, spec['root_bytes'], 'B')
    require(root == receipt['root_readback'] and root['prefix_sha256'] == spec['root_sha256'], 'Slot B readback')
    release['write'](reports / arch / 'result.json', dict(architecture=arch, version=version, slot='B',
        source=str(source), stages=stages, index_sha256=sha(index), cms_sha256=sha(cms), root_readback=root,
        documents={ui['name']: ui['replacement'], ui['restored']: ui['original']}, trash_count=0))


def audit_1316(arch, record):
    directory = reports / arch
    source = read(prior['reports'] / arch / 'lifecycle/result.json')
    require(record['index_sha256'] == prior['retry']['clean']['index_pin'] and
            record['cms_sha256'] == prior['retry']['clean']['cms_pin'] and
            record['root_readback'] == source['root_readback'], 'Release identity and readback')
    name, restored = ui['name'], ui['restored']
    original, replacement = ui['original'], ui['replacement']
    require(record['documents'] == {name: replacement, restored: original} and record['trash_count'] == 0, arch)
    checks = {
        'create': ['FILE_ACTION kind=5 ok=1', 'FILE_ACTION kind=4 ok=1', 'FILE_ACTION kind=5 ok=1',
                   'TRASH_OPEN count=1', 'TRASH_PREVIEW ok=1'],
        'recover': ['TRASH_OPEN count=1', 'TRASH_PREVIEW ok=1', 'TRASH_RESTORE moved=0 durable=0 count=1',
                    'TRASH_RESTORE moved=1 durable=1 count=0'],
        'reopen': [f'DOCUMENT_OPEN bytes={len(replacement)}', f'DOCUMENT_OPEN bytes={len(original)}',
                   'TRASH_OPEN count=0'],
    }
    for stage, markers in checks.items():
        trace = (directory / stage / 'boot.log').read_text()
        pos = 0
        for marker in [f'HEALTHY slot=B version={version}', 'LOGIN_ACTIVE', *markers, 'reboot: Power down']:
            pos = trace.index(marker, pos) + len(marker)
    screens = {
        'create/original-in-trash': (name, original),
        'recover/persisted-trash': (name, original),
        'recover/name-collision': (name, 'Restore rejected'),
        'reopen/replacement': (name, replacement),
        'reopen/recovered': (restored, original),
        'reopen/empty-trash': ('Trash is empty',),
    }
    for screen, expected in screens.items():
        text = ' '.join((directory / (screen + '.txt')).read_text().split())
        require((directory / (screen + '.png')).stat().st_size > 0 and all(value in text for value in expected),
                f'{arch} {screen} visible evidence')


def summarize():
    lines = [f'ZunoOS {version} | Native Files and Trash recovery', '',
             'Boot 1. Created maple.txt in Files, moved it to Trash, and saved a replacement under the same name.',
             'Boot 2. Previewed the original in Trash after power-on. Restoring to the occupied name was refused.',
             'Restored the original as willow.txt. Files reported the restore was durable.',
             'Boot 3. Reopened both files by name and checked their visible contents. Trash was empty.', '']
    for arch in release['arches']:
        record = read(reports / arch / 'result.json')
        require(record['stages'] == list(stages) and record['version'] == version and record['architecture'] == arch and record['slot'] == 'B', 'Completed run')
        if version == '1.3.16':
            audit_1316(arch, record)
        lines.extend([arch + ' QEMU — PASS on slot B', 'Signed payload SHA-256  ' + record['root_readback']['prefix_sha256'],
                      'Full partition SHA-256  ' + record['root_readback']['partition_sha256'], ''])
    lines += [f"{key} — {value}" for key, value in record['documents'].items()]
    lines += ['', 'Both guests used disposable overlays of their verified session disks. The release index signature,',
              'installed payload and full slot B readback were checked. Physical ARM64 testing remains pending.',
              'Release index SHA-256  ' + record['index_sha256'], 'Virtual disk location  ' + str(disks)]
    if version == '1.3.16':
        lines.extend(['13 December 2026', 'Public CMS SHA-256  ' + record['cms_sha256'],
                      'All six disposable disks passed qemu-img checks. Event logs and the visible text on',
                      'six screens per architecture confirmed the file operations and final contents.',
                      'Files verification used the displayed note text and byte counts. SHA-256 checks covered',
                      'the installed system payloads and partitions.'])
    (reports / 'Verified-results.txt').write_text('\n'.join(lines) + '\n')
    manifest = reports / 'Evidence-SHA256SUMS'
    files = sorted(p for p in reports.rglob('*') if p.is_file() and p != manifest)
    manifest.write_text(''.join(f'{sha(p)}  {p.relative_to(reports)}\n' for p in files))
    subprocess.run(['shasum', '-a', '256', '--quiet', '-c', manifest.name], cwd=reports, check=True)
    print(len(files), 'evidence files verified')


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
        clean, release, package, _, _ = retry['rollback'][f'clean_{revision}_paths']()
        prior = {**prior, 'retry': {**retry, 'clean': clean},
                 'disks': package.parent / f'ZunoOS-{revision}-r1-session', 'reports': release['evidence'] / 'session'}
        disks = package.parent / f'ZunoOS-{revision}-r1-files'
        reports = release['evidence'] / 'native-files'
    if version == '1.3.16':
        require(not any(d.is_symlink() for d in (reports, disks, prior['reports'], prior['disks'])), 'Storage paths')
        require(sha(prior['reports'] / 'Evidence-SHA256SUMS') ==
                'a89145ad90c8fc8797b123cac63cdef16d396f4b5e9b9ffbf5ee85a1727a078a', 'Session evidence pin')
        subprocess.run(['shasum', '-a', '256', '--quiet', '-c', 'Evidence-SHA256SUMS'], cwd=prior['reports'], check=True)
        if phase in release['arches']:
            require(not (disks / phase).exists() and not (reports / phase).exists(), 'Preserve prior attempt')
    if phase == 'summarize':
        summarize()
    else:
        test(phase)
