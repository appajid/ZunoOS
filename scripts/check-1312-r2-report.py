"""Verify the signed desktop's private diagnostic export and its cold persistence."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import runpy
import subprocess
import tempfile

from test_desktop import chord

scripts = Path(__file__).resolve().parent
session = runpy.run_path(str(scripts / 'check-1312-r2-session.py'))
release, require = session['release'], session['require']
bulk = release['package'].parent / 'ZunoOS-1312-r2-report'
reports = release['evidence'] / 'diagnostic-export'
arch_name = {'amd64': 'x86_64', 'arm64': 'aarch64'}


def expected_report(arch, line, version='1.3.12'):
    pattern = (rf'arch=(\S+) kernel=(7\.3\.4-zuno-m12) version={re.escape(version)} slot=B '
               r'update=ready source=A total=(\d+) available=(\d+)')
    match = re.fullmatch(pattern, line.strip())
    require(match is not None, 'Unexpected snapshot identity or update state')
    cpu, kernel, total, available = match.groups()
    require(cpu == arch_name[arch] and 0 < int(available) <= int(total), 'Invalid memory or architecture')
    return (f'ZunoOS System report\nProfile: M14.10\nArchitecture: {cpu}\nKernel: {kernel}\n'
            f'System version: {version}\nBooted slot: B\nMemory total (KiB): {total}\n'
            f'Memory available (KiB): {available}\nLast update request: ready\nRequest source slot: A\n'
            '\nValues from the last manual System refresh. Memory is a snapshot.\n'
            'The last update request is not restart approval.\n').encode()


def audit_storage(arch, disk, folder, samples, candidate=release):
    vm = session['retry']['rollback']['trial']['support']
    rescue = candidate['package'] / 'media' / arch / 'managed-alpha-rescue.img'
    rows = json.loads((candidate['package']/'release-index.json').read_bytes())['artifacts']
    entry, = [row for row in rows if row['path'] == str(rescue.relative_to(candidate['package']))]
    require(candidate['sha'](rescue) == entry['sha256'] and not disk.stat().st_mode & 0o222, 'Observer inputs')
    keys = json.loads((scripts.parent/'config/c2-credentials.local.json').read_bytes())[arch]
    with tempfile.TemporaryDirectory() as tmp:
        log = Path(tmp)/'rescue.log'
        guest = vm['Guest'](arch, rescue, log, Path(tmp), vm['disk_args'](disk, 'qcow2', 'report-test', True),
                            readonly=True, prioritize_os_disk=True)
        try:
            vm['prompt'](guest)
            vm['check'](guest, 'test "$(cat /sys/block/vdb/serial)" = report-test; test "$(blockdev --getro /dev/vdb)" = 1')
            guest.send('IFS= read -r key; printf %s "$key" | cryptsetup open --readonly --key-file - /dev/vdb6 reportstate && echo STATE_OPEN; unset key')
            guest.send(keys['disk'])
            guest.wait('STATE_OPEN')
            vm['check'](guest, 'mkdir /run/audit; mount -o ro,noload /dev/mapper/reportstate /run/audit')
            for name, data in samples.items():
                digest = hashlib.sha256(data).hexdigest()
                vm['check'](guest, f'cd /run/audit/zuno-user && test -f {name} && test ! -L {name} && '
                          f'test "$(stat -c %a:%u:%h {name})" = 600:996:1 && stat -c "%a:%u:%h %n" {name} && '
                          f'echo "{digest}  {name}" | sha256sum -c && sha256sum {name}')
                require(f'{digest}  {name}'.encode() in log.read_bytes(), 'Missing measured report hash')
            vm['check'](guest, 'umount /run/audit; cryptsetup close reportstate')
            guest.shutdown('poweroff -f')
        finally:
            guest.close()
        runpy.run_path(str(scripts/'run-rc2-signed.py'))['credentials_absent'](log, keys)
        (folder/'rescue.log').write_bytes(log.read_bytes())


def run(arch, attempt, *, version='1.3.12', candidate=release, location=None, source=None, reference=None):
    disk_root, report_root = location or (bulk, reports)
    reference = reference or session['authenticated_slot_b_digest'](arch)
    folder = report_root/arch
    folder.mkdir(parents=True, exist_ok=True)
    directory = disk_root/arch
    directory.mkdir(parents=True, exist_ok=True)
    samples = {}

    def export(ui):
        for trigger, save in [(lambda: ui.q.key('f12'), lambda: ui.q.key('s')),
                              (lambda: ui.q.key('r'), lambda: ui.click(600,560))]:
            ui.event('SYSTEM_SNAPSHOT valid=1 ', trigger)
            data = expected_report(arch, ui.guest.wait('\n').decode(), version)
            ui.event('REPORT_SAVED ok=1 file=', save)
            row = re.fullmatch(r'(system-report-\d{3}\.txt) bytes=(\d+)', ui.guest.wait('\n').decode().strip())
            require(row is not None and int(row[2]) == len(data) <= 2048, 'Export name and size')
            require(row[1] not in samples, 'Existing report overwritten')
            samples[row[1]] = data
        ui.snap('saved')
        ui.event('SYSTEM_RETURN page=0', lambda: ui.q.key('esc'))

    def reopen(ui):
        ui.event('PAGE id=1', lambda: chord(ui.q,'ctrl','1'))
        for name, data in samples.items():
            chord(ui.q,'ctrl','f')
            ui.q.key('esc')
            chord(ui.q,'ctrl','f')
            ui.event(f'SEARCH bytes={len(name)} matches=1', lambda: ui.type_text(name))
            ui.q.key('ret')
            ui.event(f'DOCUMENT_OPEN bytes={len(data)}', lambda: ui.q.key('ret'))
            ui.snap(name[:-4])
        ui.q.key('esc')
        ui.q.key('esc')

    parent = str(source or session['bulk']/arch/'session-1')
    for workflow in (export, reopen):
        label = f'{workflow.__name__}-{attempt}'
        session['desktop']['exercise'](arch,'desktop',label,parent,'reboot',location=(disk_root,report_root),
            expected_version=version,expected_slot='B',workflow=workflow,memory_mib=1024)
        trace = (folder/label/'boot.log').read_text()
        require(trace.count('GRUB_SELECT slot=B') == 1 and 'reboot: Power down' in trace
                and 'HEALTH_FAILED' not in trace, 'Ordinary healthy boot')
        parent = label
    image = directory/(parent+'.qcow2')
    audit_storage(arch,image,folder/parent,samples,candidate)
    root = session['retry']['rollback']['trial']['hash_root'](image,directory,0,'B')
    require(root['bytes']==2**30 and root['partition_sha256']==reference, 'Signed slot B readback')
    result = dict(architecture=arch, version=version, slot_B_sha256=reference,
                  index_sha256=candidate['sha'](candidate['package']/'release-index.json'),
                  reports={n:dict(bytes=len(d),sha256=hashlib.sha256(d).hexdigest(),mode='0600',uid=996)
                           for n,d in samples.items()})
    (folder/parent/'result.json').write_text(json.dumps(result,indent=2)+'\n')
    print(arch, 'passed both private exports, cold reopen and read-only rescue audit', flush=True)


def summarize(attempt, *, reports=reports, label='1.3.12 revision 2', version='1.3.12', date='9 December 2026'):
    files = []
    lines = [f'ZunoOS Managed Alpha {label}', date,
             'Beta readiness gate — private System report export', '',
             'Tester instructions', '',
             '1. From Home, press F12 to open System. Press R to refresh the snapshot.',
             '2. Choose Save report or press S. The status line gives the filename in Personal.',
             '3. Open Files, search for that filename and open it to review the contents.',
             '   Each save creates a new numbered plain-text file. You choose whether to share it.',
             '', 'Verified results', '']
    for arch in arch_name:
        saved = reports/arch/f'export-{attempt}'
        reopened = reports/arch/f'reopen-{attempt}'
        result = json.loads((reopened/'result.json').read_bytes())
        require(result['architecture'] == arch and result['version'] == version and len(result['reports']) == 2, 'Incomplete gate')
        for name, obs in result['reports'].items():
            preview = (reopened/name).read_text()
            require(name in preview and 'ZunoOS System report' in preview, 'Expected report in Files preview')
            lines.append(f"{arch}   {name}   {obs['bytes']} bytes   SHA-256 {obs['sha256']}")
        lines.extend(['Full slot B SHA-256  '+result['slot_B_sha256'], ''])
        files.extend(p for folder in (saved,reopened) for p in folder.iterdir() if p.is_file())
    lines += ['Both guests used two vCPUs and 1 GiB RAM. Each exported once by keyboard, then',
              'refreshed and exported by pointer. Both files reopened via Files after a cold boot.',
              'An independent QEMU boot of the signed rescue medium mounted the encrypted state',
              'read-only with journal replay disabled. Each file was regular, singly linked, owned by',
              'the desktop user (UID 996), mode 0600, with the exact SHA-256 of its expected text.',
              'The expected text was reconstructed from the snapshot logged before each export.',
              '', 'Exported fields were the report profile, architecture, kernel, system version,',
              'boot slot, total and available memory, and last update request state and source slot.',
              f'M14.10 in Profile is the inherited diagnostic label. System version identifies {version}.',
              'The .txt files alongside the preview screenshots contain OCR of the Files window.',
              'Exact matches exclude additional fields, logs, credentials and personal paths in',
              'these four files. This gate covers the System export from confirmed slot B.',
              '', 'Both full slot B partitions matched the authenticated release inventory.',
              'Disposable overlays were on Seagate. Evidence is on Macintosh HD2.',
              'Overall Beta admission and physical ARM64 testing remain pending.',
              '', 'Release-index SHA-256  '+result['index_sha256']]
    report = reports/'Verified-results.txt'
    report.write_text('\n'.join(lines)+'\n')
    files.append(report)
    sums = reports/'Evidence-SHA256SUMS'
    sums.write_text(''.join(f"{release['sha'](p)}  {p.relative_to(reports)}\n" for p in sorted(files)))
    subprocess.run(['shasum','-a','256','--quiet','-c',sums.name], cwd=reports,check=True)
    print(f'{len(files)} evidence files verified')


if __name__ == '__main__':
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('arch',choices=['amd64','arm64','summarize'])
    parser.add_argument('attempt',type=int)
    args = parser.parse_args()
    if args.arch == 'summarize':
        summarize(args.attempt)
    else:
        run(args.arch,args.attempt)
