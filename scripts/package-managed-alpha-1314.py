"""Package signed 1.3.14 updates with the verified desktop-picker rescue installers."""
import argparse
import os
from pathlib import Path
import runpy

common = runpy.run_path(str(Path(__file__).with_name('package-managed-alpha-1313.py')))
build, trust, enrollment, sha, require, arches = (
    common[key] for key in ('build', 'trust', 'enrollment', 'sha', 'require', 'arches'))
previous = common['package']
version = '1.3.14'
target = '1314-r1'
candidate = 'managed-alpha-1-3-14-qemu-r1'
package = previous.with_name('ZunoOS-managed-alpha-1.3.14-qemu-r1')
evidence = build / 'managed-alpha-1314-index-r1'
updates = build / 'full-personal-1314-r1'
disks = package.parent / 'ZunoOS-1314-r1-package-tests'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('phase', choices=(*arches, 'freeze', 'preflight', 'finalize'))
    phase = parser.parse_args().phase
    paths = dict(package=package, evidence=evidence)
    if phase == 'freeze':
        common['freeze'](**paths, previous=previous, updates=updates, candidate=candidate, version=version,
            prior_digest='a2a8e29f471484f71003d231cb6ab2cbf87359093597e24dc5da2b7b65dfcc0a',
            request_digest='66fcdc3f580fa2b4338081a6ee26601a4ea8ed1aa05a102a8beb8088579e0d94',
            change='Files reports when Personal storage is full and lets the user retry after freeing space. '
                   'The evidence records the two saved notes across update, rollback and desktop picker retry.')
    elif phase in arches:
        common['qualify'](phase, **paths, disks=disks, version=version)
    elif phase == 'preflight':
        common['preflight'](**paths, target=target)
    else:
        note = ''
        first = evidence / 'first-attempt/arm64/update/boot.log'
        if first.exists():
            trace = first.read_text()
            require(all(marker in trace for marker in ('ERROR worker query timed out',
                'INSTALL_WORKER_COMPLETE verified_exit=0', 'ZUNO_UPDATE_UI REFUSED')), 'First ARM64 attempt')
            note = ('ARM64 needed a second desktop run. During simultaneous package checks, the original '
                    '1.3.10 desktop reported refusal after its worker-status query timed out. The installation '
                    'worker later recorded success. The first attempt did not qualify the UI or boot result. '
                    'The fresh-disk rerun used identical media. This picker status issue remains open. '
                    'The first-attempt directory retains the original evidence.\n\n')
        common['finalize'](**paths, version=version, target=target, date='11 December 2026', qualification_note=note)


if __name__ == '__main__':
    os.umask(0o077)
    main()
