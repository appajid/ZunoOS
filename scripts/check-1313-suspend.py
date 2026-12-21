"""Exercise lock before suspend, authenticated wake and cold boot on the signed desktop."""
import argparse
import os
from pathlib import Path
import runpy
import subprocess

scripts = Path(__file__).resolve().parent
pressure = runpy.run_path(str(scripts / 'check-1313-pressure.py'))
suspend = runpy.run_path(str(scripts / 'check-1312-r2-suspend.py'))
release, package, require, read, sha, prior = (
    pressure[key] for key in ('release', 'package', 'require', 'read', 'sha', 'prior')
)
bulk = package.parent / 'ZunoOS-1313-r1-suspend'
reports = release['evidence'] / 'repeated-suspend'
pins = prior['retry']['clean']
hotplug = pressure['hotplug']
fixture_root = pressure['bulk']
version = '1.3.13'


def test(arch):
    index, cms = package / 'release-index.json', package / 'release-index.cms'
    require(sha(index) == pins['index_pin'] and sha(cms) == pins['cms_pin'], 'Reviewed release')
    r = release['r']
    r['verify']['check_index_bytes'](r['openssl'], index.read_bytes(), cms.read_bytes(),
                                     release['trust'], release['enrollment'])
    inventory = package / 'inventory/source-inventory.json'
    document = read(index)
    require(document['version'] == version and document['candidate'] == release['candidate'], 'Signed candidate')
    require(sha(inventory) == document['source_inventory_sha256'], 'Authenticated inventory')
    spec = read(inventory)['architectures'][arch]
    source = read(hotplug['reports'] / arch / 'result.json')
    require(source['architecture'] == arch and source['version'] == version and source['slot'] == 'B'
            and source['index_sha256'] == sha(index) and source['cms_sha256'] == sha(cms)
            and source['root_readback']['prefix_sha256'] == spec['root_sha256'], 'Verified slot B guest')
    suspend['run'](arch, 1, version=version, candidate=release, location=(bulk, reports),
                   fixture=fixture_root / arch / 'fixture-1.qcow2', parent=hotplug['bulk'] / arch / 'reopen.qcow2',
                   signed=source['root_readback']['partition_sha256'])
    suspend['normal_boot'](arch, 1, version=version, location=(bulk, reports))
    directory = bulk / arch
    root = prior['retry']['rollback']['trial']['hash_root'](directory / 'cold-1.qcow2', directory, spec['root_bytes'], 'B')
    require(root == source['root_readback'], 'Full partition and signed payload after cold boot')
    release['write'](reports / arch / 'cold-1/result.json', dict(architecture=arch, version=version, slot='B',
        root_readback=root, index_sha256=sha(index), cms_sha256=sha(cms)))


def summarize():
    lines = [f'ZunoOS Managed Alpha {version} | Suspend, wake and cold boot', '']
    for arch, mode, wake in [('amd64', 'deep', 'QMP'), ('arm64', 's2idle', 'RTC IRQ')]:
        series = read(reports / arch / 'cycles-1/result.json')
        cold = read(reports / arch / 'cold-1/result.json')
        require(series['version'] == cold['version'] == version and series['architecture'] == cold['architecture'] == arch
                and series['index_sha256'] == cold['index_sha256'] == pins['index_pin'] and cold['cms_sha256'] == pins['cms_pin'],
                'Same release for both boots')
        require([row['cycle'] for row in series['cycles']] == [1, 2, 3] and
                all(row['sleep_mode'] == mode and row['wake'] == wake and row['locked_before_sleep'] and
                    row['refused_wrong_password'] and row['same_session'] for row in series['cycles']), 'Cycle records')
        lines += [f'{arch} QEMU — PASS, three cycles in {mode}, wake via {wake}, cold boot on slot B.',
                  'Post-cold-boot signed payload SHA-256  ' + cold['root_readback']['prefix_sha256'], '']
    lines += ['In each cycle the lock screen appeared and the sleep guard confirmed it before kernel suspend entry.',
              'Wake advanced the kernel suspend-success counter once. The lock refused a wrong password.',
              'The correct password unlocked the same desktop, and Files opened. The boot ID and session persisted.',
              'x86-64 used a QEMU monitor wake from deep sleep. ARM64 used the PL031 RTC interrupt from s2idle.',
              'Each guest used two vCPUs and 1 GiB RAM. A temporary QA serial console recorded the sleep checks.',
              f'An ordinary cold boot then reached the graphical {version} desktop on B and shut down cleanly.',
              'Both final slot B payloads matched the signed inventory. Physical ARM64 testing remains pending.']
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
    parser.add_argument('--version', choices=('1.3.13', '1.3.14'), default='1.3.13')
    args = parser.parse_args()
    phase, version = args.phase, args.version
    if version == '1.3.14':
        pins, release, package, _, _ = prior['retry']['rollback']['clean_1314_paths']()
        hotplug = {**hotplug, 'bulk': package.parent / 'ZunoOS-1314-r1-hotplug',
                   'reports': release['evidence'] / 'usb-input-hotplug'}
        fixture_root = package.parent / 'ZunoOS-1314-r1-pressure'
        bulk = package.parent / 'ZunoOS-1314-r1-suspend'
        reports = release['evidence'] / 'repeated-suspend'
    if phase == 'summarize':
        summarize()
    else:
        test(phase)
