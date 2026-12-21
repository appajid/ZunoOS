"""Qualify encrypted-disk refusal and recovery on the signed desktop."""
import argparse
import os
from pathlib import Path
import runpy
import subprocess

scripts = Path(__file__).resolve().parent
boots = runpy.run_path(str(scripts / 'check-1313-cold-boots.py'))
recovery = runpy.run_path(str(scripts / 'check-1312-r2-disk-recovery.py'))
release, read, sha, require = (boots[key] for key in ('release', 'read', 'sha', 'require'))
bulk = boots['package'].parent / 'ZunoOS-1313-r1-disk-recovery'
reports = release['evidence'] / 'encrypted-disk-recovery'
boot_disks, boot_reports = boots['bulk'], boots['reports']
version = '1.3.13'


def test(arch):
    reference, size = boots['verified_source'](arch)
    require(read(boot_reports / arch / 'series-1/root-readback.json') == reference, 'Previous cold boot')
    source = boot_disks / arch / 'series-1/boot-5.qcow2'
    root = recovery['run'](arch, 1, candidate=release, version=version, location=(bulk, reports),
                           source=source, signed=reference['partition_sha256'], payload_bytes=size)
    require(root == reference, 'Signed payload and complete slot B after recovery')
    recovery['compare_refused_state'](arch, 1, candidate=release, location=(bulk, reports), source=source)
    release['write'](reports / arch / 'ordinary-1/root-readback.json', root)


def summarize():
    lines = [f'ZunoOS Managed Alpha {version} | Encrypted-disk recovery', '']
    for arch in release['arches']:
        result = read(reports / arch / 'ordinary-1/result.json')
        state = read(reports / arch / 'refused-1/encrypted-partition.json')
        root, _ = boots['verified_source'](arch)
        require(result['version'] == version and result['architecture'] == arch and result['rejected_disk_attempts'] == 3
                and result['index_sha256'] == sha(release['package'] / 'release-index.json')
                and result['rejected_graphical_logins'] == 1 and result['slot_B_sha256'] == root['partition_sha256']
                and read(reports / arch / 'ordinary-1/root-readback.json') == root, 'Completed recovery')
        for phase in ('recovery-1', 'ordinary-1'):
            preview = (reports / arch / phase / 'recovered-note.txt').read_text().splitlines()
            require(result['content'] in preview and result['note'] == recovery['files']['restored']
                    and result['content'] == recovery['files']['original'], 'Saved note identity and displayed text')
        require(state['bytes'] > 0 and state['before_sha256'] == state['after_sha256']
                and state['allocated_overlay_bytes_in_partition'] == 0, 'Encrypted state preserved')
        lines += [arch + ' QEMU — PASS on signed slot B',
                  f"Encrypted partition before and after refusal ({state['bytes']} bytes)  {state['after_sha256']}",
                  'Recovered file  ' + result['note'] + ' — ' + result['content'], '']
    lines += ['Each guest rejected three wrong disk passphrases and powered off before graphical login.',
              'The enrolled recovery passphrase unlocked the next boot. The greeter refused an incorrect account',
              'password, accepted the correct one, and Files reopened the saved note with the expected text.',
              'A further cold boot accepted the normal disk passphrase and reopened the same note.',
              'Signed rescue read both complete encrypted partitions read-only, before and after the refused boot.',
              'The final slot B payloads and full partitions matched the verified release references.',
              'This test used intact encrypted storage and separate QA disk, recovery and account credentials.',
              'Physical ARM64 testing remains pending.']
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
    parser.add_argument('--version', choices=('1.3.13', '1.3.14'), default='1.3.13')
    args = parser.parse_args()
    phase, version = args.phase, args.version
    if version == '1.3.14':
        release, boot_disks, boot_reports = boots['use_1314']()
        bulk = boot_disks.parent / 'ZunoOS-1314-r1-disk-recovery'
        reports = release['evidence'] / 'encrypted-disk-recovery'
    if phase == 'summarize':
        summarize()
    else:
        test(phase)
