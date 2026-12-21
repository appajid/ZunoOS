"""Recover maple.txt and willow.txt using signed 1.3.13 rescue on each QEMU architecture."""
import argparse
import os
from pathlib import Path
import runpy

scripts = Path(__file__).resolve().parent
previous = runpy.run_path(str(scripts / 'check-1313-disk-recovery.py'))
salvage = runpy.run_path(str(scripts / 'check-1312-r2-file-salvage.py'))
boots = previous['boots']
release, read, require = (previous[key] for key in ('release', 'read', 'require'))
bulk = boots['package'].parent / 'ZunoOS-1313-r1-file-salvage'
reports = release['evidence'] / 'offline-file-recovery'


def test(arch, attempt):
    reference, size = boots['verified_source'](arch)
    require(read(previous['reports'] / arch / 'ordinary-1/root-readback.json') == reference, 'Recovery source')
    session = boots['prior']
    target = read(session['reports'] / arch / 'lifecycle/result.json')
    require(target['root_readback'] == reference and target['version'] == '1.3.13' and target['slot'] == 'B',
            'Target installation')
    readbacks = salvage['run'](arch, attempt, candidate=release, version='1.3.13', location=(bulk, reports),
        source=previous['bulk'] / arch / 'ordinary-1.qcow2', parent=session['disks'] / arch / 'lifecycle.qcow2',
        expected=reference['partition_sha256'], payload_bytes=size)
    require(readbacks == [reference, reference], 'Source and final restored target match signed references')
    release['write'](reports / arch / f'audit-{attempt}/readbacks.json', dict(source=readbacks[0], target=readbacks[1]))


if __name__ == '__main__':
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('phase', choices=(*release['arches'], 'summarize'))
    parser.add_argument('attempt', type=int, nargs='?', default=1)
    args = parser.parse_args()
    if args.phase == 'summarize':
        references = {}
        for arch in release['arches']:
            root, _ = boots['verified_source'](arch)
            require(read(reports / arch / f'audit-{args.attempt}/readbacks.json') == dict(source=root, target=root),
                    'Completed readbacks')
            references[arch] = root['partition_sha256']
        salvage['summarize'](args.attempt, reports=reports, version='1.3.13', label='1.3.13', references=references)
    else:
        test(args.phase, args.attempt)
