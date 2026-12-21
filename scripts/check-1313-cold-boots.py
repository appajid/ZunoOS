"""Verify five consecutive graphical cold boots of a signed ZunoOS release."""
import argparse
import os
from pathlib import Path
import runpy

scripts = Path(__file__).resolve().parent
previous = runpy.run_path(str(scripts / 'check-1313-report.py'))
boots = runpy.run_path(str(scripts / 'check-1312-r2-cold-boots.py'))
release, package, require, read, sha, prior = (
    previous[key] for key in ('release', 'package', 'require', 'read', 'sha', 'prior')
)
bulk = package.parent / 'ZunoOS-1313-r1-cold-boots'
reports = release['evidence'] / 'consecutive-cold-boots'
pins = prior['retry']['clean']
export_reports = previous['reports']
export_disks = previous['bulk']
suspend_reports = previous['suspend']['reports']
version = '1.3.13'


def verified_source(arch):
    index, cms = package / 'release-index.json', package / 'release-index.cms'
    require(sha(index) == pins['index_pin'] and sha(cms) == pins['cms_pin'], 'Reviewed release')
    r = release['r']
    r['verify']['check_index_bytes'](r['openssl'], index.read_bytes(), cms.read_bytes(), release['trust'], release['enrollment'])
    inventory = package / 'inventory/source-inventory.json'
    document = read(index)
    require(document['version'] == version and document['candidate'] == release['candidate'], 'Signed candidate')
    require(sha(inventory) == document['source_inventory_sha256'], 'Authenticated inventory')
    spec = read(inventory)['architectures'][arch]
    exported = read(export_reports / arch / 'reopen-1/result.json')
    cold = read(suspend_reports / arch / 'cold-1/result.json')
    root = cold['root_readback']
    require(exported['architecture'] == cold['architecture'] == arch and cold['slot'] == 'B'
            and exported['version'] == cold['version'] == version and cold['cms_sha256'] == sha(cms)
            and exported['index_sha256'] == cold['index_sha256'] == sha(index)
            and exported['slot_B_sha256'] == root['partition_sha256'] and root['prefix_sha256'] == spec['root_sha256'],
            'Verified guest from the diagnostic export gate')
    return root, spec['root_bytes']


def test(arch, attempt):
    reference, length = verified_source(arch)
    root = boots['run'](arch, attempt, version=version, candidate=release, location=(bulk, reports),
                        source=export_disks / arch / 'reopen-1', expected=reference['partition_sha256'],
                        payload_bytes=length)
    require(root == reference, 'Post-series signed payload and full slot B match')
    release['write'](reports / arch / f'series-{attempt}' / 'root-readback.json', root)


def use_1314():
    global pins, release, package, export_disks, export_reports, suspend_reports, bulk, reports, version
    version = '1.3.14'
    pins, release, package, _, _ = prior['retry']['rollback']['clean_1314_paths']()
    export_disks = package.parent / 'ZunoOS-1314-r1-report'
    export_reports = release['evidence'] / 'diagnostic-export'
    suspend_reports = release['evidence'] / 'repeated-suspend'
    bulk = package.parent / 'ZunoOS-1314-r1-cold-boots'
    reports = release['evidence'] / 'consecutive-cold-boots'
    return release, bulk, reports


if __name__ == '__main__':
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('phase', choices=(*release['arches'], 'summarize'))
    parser.add_argument('attempt', type=int, nargs='?', default=1)
    parser.add_argument('--version', choices=('1.3.13', '1.3.14'), default='1.3.13')
    args = parser.parse_args()
    date = '9 December 2026'
    if args.version == '1.3.14':
        use_1314()
        date = '12 December 2026'
    if args.phase == 'summarize':
        references = {}
        for arch in release['arches']:
            root, _ = verified_source(arch)
            require(read(reports / arch / f'series-{args.attempt}' / 'root-readback.json') == root, 'Final readback')
            references[arch] = root['partition_sha256']
        boots['summarize'](args.attempt, reports=reports, label=version, references=references, date=date)
    else:
        test(args.phase, args.attempt)
