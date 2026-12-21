"""Verify private desktop diagnostic exports after the signed candidate's suspend gate."""
import argparse
import os
from pathlib import Path
import runpy

scripts = Path(__file__).resolve().parent
suspend = runpy.run_path(str(scripts / 'check-1313-suspend.py'))
report = runpy.run_path(str(scripts / 'check-1312-r2-report.py'))
release, package, require, read, sha, prior = (
    suspend[key] for key in ('release', 'package', 'require', 'read', 'sha', 'prior')
)
bulk = package.parent / 'ZunoOS-1313-r1-report'
reports = release['evidence'] / 'diagnostic-export'
pins = prior['retry']['clean']


def test(arch, attempt, version):
    index, cms = package / 'release-index.json', package / 'release-index.cms'
    require(sha(index) == pins['index_pin'] and sha(cms) == pins['cms_pin'], 'Reviewed release')
    r = release['r']
    r['verify']['check_index_bytes'](r['openssl'], index.read_bytes(), cms.read_bytes(),
                                     release['trust'], release['enrollment'])
    inventory = package / 'inventory/source-inventory.json'
    document = read(index)
    require(document['version'] == version and document['candidate'] == release['candidate'], 'Signed candidate')
    require(sha(inventory) == document['source_inventory_sha256'], 'Authenticated inventory')
    source = read(suspend['reports'] / arch / 'cold-1/result.json')
    require(source['architecture'] == arch and source['version'] == version and source['slot'] == 'B'
            and source['index_sha256'] == sha(index) and source['cms_sha256'] == sha(cms)
            and source['root_readback']['prefix_sha256'] == read(inventory)['architectures'][arch]['root_sha256'],
            'Verified cold boot after suspend')
    report['run'](arch, attempt, version=version, candidate=release, location=(bulk, reports),
                  source=suspend['bulk'] / arch / 'cold-1', reference=source['root_readback']['partition_sha256'])


if __name__ == '__main__':
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('phase', choices=(*release['arches'], 'summarize'))
    parser.add_argument('attempt', type=int, nargs='?', default=1)
    parser.add_argument('--version', choices=('1.3.13', '1.3.14'), default='1.3.13')
    args = parser.parse_args()
    date = '9 December 2026'
    if args.version == '1.3.14':
        pins, release, package, _, _ = prior['retry']['rollback']['clean_1314_paths']()
        suspend = {**suspend, 'bulk': package.parent / 'ZunoOS-1314-r1-suspend',
                   'reports': release['evidence'] / 'repeated-suspend'}
        bulk = package.parent / 'ZunoOS-1314-r1-report'
        reports = release['evidence'] / 'diagnostic-export'
        date = '12 December 2026'
    if args.phase == 'summarize':
        report['summarize'](args.attempt, reports=reports, version=args.version, label=args.version, date=date)
    else:
        test(args.phase, args.attempt, args.version)
