"""Verify a native Files save across loss of guest power on signed 1.3.13."""
import argparse
import hashlib
import os
from pathlib import Path
import runpy
import subprocess

scripts = Path(__file__).resolve().parent
previous = runpy.run_path(str(scripts / 'check-1313-file-salvage.py'))
cut = runpy.run_path(str(scripts / 'check-1312-r2-interrupted-save.py'))
audit = runpy.run_path(str(scripts / 'check-1312-r2-report.py'))['audit_storage']
boots, release, read, require = (previous[k] for k in ('boots', 'release', 'read', 'require'))
bulk = boots['package'].parent / 'ZunoOS-1313-r1-interrupted-save'
reports = release['evidence'] / 'interrupted-file-save'
notes = {name: body.encode() for name, body in (cut['first'], cut['second'])}


def test(arch, attempt):
    reference, length = boots['verified_source'](arch)
    require(read(previous['reports'] / arch / 'audit-1/readbacks.json')['target'] == reference, 'Verified source')
    root = cut['test'](arch, attempt, version='1.3.13', location=(bulk, reports),
                       source=previous['bulk'] / arch / 'cold-1', expected=reference['partition_sha256'],
                       payload_bytes=length)
    require(root == reference, 'Signed payload and complete slot B after recovery')
    label = f'confirm-{attempt}'
    folder = reports / arch / label
    audit(arch, bulk / arch / (label + '.qcow2'), folder, notes, candidate=release)
    measured = {}
    lines = (folder / 'rescue.log').read_text().splitlines()
    for name, body in notes.items():
        digest = hashlib.sha256(body).hexdigest()
        require(any(line.removeprefix('ZUNO_RESCUE# ') == f'{digest}  {name}' for line in lines), 'Measured note hash')
        measured[name] = digest
    release['write'](folder / 'result.json', dict(architecture=arch, version='1.3.13', slot='B',
        files=measured, cut_after_ack=True, root_readback=root))


def summarize(attempt):
    lines = ['ZunoOS Managed Alpha 1.3.13 | Interrupted save in native Files', '',
             'On each architecture, Files acknowledged saving copper.txt. The harness immediately killed its QEMU process',
             'and checked for SIGKILL termination. The guest had no orderly shutdown. On the next cold boot, Files',
             'reopened copper.txt and saved birch.txt. Following an orderly shutdown, a third boot reopened both notes.',
             'The UI checks compared the expected byte counts and displayed text. Signed rescue independently',
             'hashed both files on the powered-off disk mounted read-only with journal replay disabled.', '']
    evidence = []
    for arch in release['arches']:
        root, _ = boots['verified_source'](arch)
        result = read(reports / arch / f'confirm-{attempt}/result.json')
        require(result['architecture'] == arch and result['cut_after_ack'] and result['root_readback'] == root
                and result['files'] == {n: hashlib.sha256(b).hexdigest() for n, b in notes.items()}, 'Complete result')
        lines += [arch + ' QEMU — PASS on signed slot B', 'Full slot B SHA-256  ' + root['partition_sha256']]
        for stage in ('cut', 'recover', 'confirm'):
            evidence.extend(p for p in (reports / arch / f'{stage}-{attempt}').iterdir() if p.is_file())
    lines.append('')
    for name, body in notes.items():
        lines += [f'{name} — {body.decode()}', 'SHA-256  ' + hashlib.sha256(body).hexdigest()]
    lines += ['', 'One guest power cut per architecture, with 1 GiB RAM and two vCPUs. Power was cut after the save',
              'acknowledgement. The host storage cache stayed powered. Physical ARM64 testing remains pending.']
    report = reports / 'Verified-results.txt'
    report.write_text('\n'.join(lines) + '\n')
    evidence.append(report)
    manifest = reports / 'Evidence-SHA256SUMS'
    manifest.write_text(''.join(f"{release['sha'](p)}  {p.relative_to(reports)}\n" for p in sorted(evidence)))
    subprocess.run(['shasum', '-a', '256', '--quiet', '-c', manifest.name], cwd=reports, check=True)
    print(len(evidence), 'evidence files verified')


if __name__ == '__main__':
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('phase', choices=(*release['arches'], 'summarize'))
    parser.add_argument('attempt', type=int, nargs='?', default=1)
    args = parser.parse_args()
    if args.phase == 'summarize':
        summarize(args.attempt)
    else:
        test(args.phase, args.attempt)
