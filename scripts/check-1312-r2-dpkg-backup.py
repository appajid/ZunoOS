"""Inspect Debian database backups in a disposable signed slot B guest."""
import argparse
import base64
import json
import re
import shutil
import subprocess
import os
from pathlib import Path
import runpy

scripts = Path(__file__).resolve().parent
pressure = runpy.run_path(str(scripts / 'check-1312-r2-pressure.py'))
session = pressure['session']
release, require, check = session['release'], session['require'], pressure['check']
bulk = release['package'].parent / 'ZunoOS-1312-r2-dpkg-backup'
reports = release['evidence'] / 'dpkg-backup'


def diagnose(ui):
    g = ui.guest
    check(g, "systemctl cat dpkg-db-backup.service dpkg-db-backup.timer; "
          "for p in /var/backups /var/lib/dpkg /var/lib/dpkg/status /state; do "
          "ls -ld \"$p\" || :; findmnt -no TARGET,FSTYPE,OPTIONS -T \"$p\" || :; done; "
          "ls -l /usr/libexec/dpkg/*backup* || :; cat /usr/libexec/dpkg/dpkg-db-backup || :")
    check(g, "systemctl start dpkg-db-backup.service || :; "
          "systemctl show dpkg-db-backup.service -p Result -p ExecMainStatus -p ConditionResult; "
          "journalctl -b -u dpkg-db-backup.service --no-pager -n 28 -o cat")


def run(arch, label):
    expected = session['authenticated_slot_b_digest'](arch)
    source = pressure['bulk'] / arch / 'fixture-1'
    (bulk / arch).mkdir(parents=True, exist_ok=True)
    (reports / arch).mkdir(parents=True, exist_ok=True)
    session['desktop']['exercise'](arch, 'desktop', label, str(source), 'reboot',
        location=(bulk, reports), workflow=live if label.startswith('live-') else diagnose, qa_serial_setup=pressure['restore_boot'],
        expected_slot='B', expected_version='1.3.12', memory_mib=1024)
    digest = session['retry']['rollback']['trial']['hash_root'](bulk / arch / (label+'.qcow2'), bulk / arch, 0, 'B')
    require(digest['partition_sha256'] == expected, 'Signed slot identity')
    print(arch, label, expected, flush=True)


def console(g):
    g.send("stty -echo; echo DPKG_''CONSOLE_READY")
    g.wait("DPKG_CONSOLE_READY",timeout=60)


def verify_backup(ui):
    g = ui.guest
    # Validate all five outputs independently of the vendor script's exit status.
    check(g, 'test "$(stat -c %a:%u:%g /state/dpkg-backups)" = 700:0:0; '
          'findmnt -no SOURCE,FSTYPE,OPTIONS /state; test "$(findmnt -no FSTYPE /state)" = ext4; '
          'test "$(findmnt -no FSTYPE -T /var/lib/dpkg)" = squashfs; '
          'test "$(findmnt -no FSTYPE -T /var/backups)" = squashfs; '
          'systemctl is-active dpkg-db-backup.timer; systemctl cat dpkg-db-backup.service; '
          'systemctl show dpkg-db-backup.timer -p LastTriggerUSec -p NextElapseUSecRealtime')
    verify = ('cd /state/dpkg-backups; for f in arch status diversions statoverride; do '
              'test -f "dpkg.$f.0"; if test -e "/var/lib/dpkg/$f"; then '
              'cmp "/var/lib/dpkg/$f" "dpkg.$f.0"; else test ! -s "dpkg.$f.0"; fi; done; '
              'tar -df alternatives.tar.0 -C /var/lib/dpkg; '
              'tar -tf alternatives.tar.0 | sed "s:/$::" | LC_ALL=C sort >/run/archived-names; '
              '(cd /var/lib/dpkg; find alternatives -print | LC_ALL=C sort) >/run/live-names; '
              'cmp /run/archived-names /run/live-names; test ! -e dpkg.status.1.gz; '
              'sha256sum *.0; stat -c "%n %i %s %Y %Z" *.0')
    if ui.out.name.startswith('fixed-'):
        # The frozen parent has an overdue daily timer. Observe its first activation
        # before issuing any manual start.
        check(g, 'for i in $(seq 1 40); do test -f /state/dpkg-backups/alternatives.tar.0 && break; sleep 1; done; '
              'test -f /state/dpkg-backups/alternatives.tar.0; systemctl show dpkg-db-backup.service '
              '-p Result -p ExecMainStatus -p ExecMainStartTimestampMonotonic; '
              'test "$(systemctl show -p ExecMainStartTimestampMonotonic --value dpkg-db-backup.service)" != 0')
    check(g, verify)
    check(g, 'systemctl start dpkg-db-backup.service; '
          'test "$(systemctl show -p Result --value dpkg-db-backup.service)" = success; '
          'test "$(systemctl show -p ExecMainStatus --value dpkg-db-backup.service)" = 0; '
          'journalctl -b -u dpkg-db-backup.service --no-pager -o cat')
    check(g, verify)
    check(g, 'du -sk /state/dpkg-backups; echo BACKUP_VERIFIED')


def live(ui):
    g = ui.guest
    check(g, 'if systemctl start dpkg-db-backup.service; then exit 1; fi; '
          'test "$(systemctl show -p ExecMainStatus --value dpkg-db-backup.service)" = 4')
    conf = scripts.parent/'packaging/dpkg-backup'
    for source, dest in [('state.conf','/run/systemd/system/dpkg-db-backup.service.d/state.conf'),
                         ('zuno-dpkg-backup.conf','/run/tmpfiles.d/zuno-dpkg-backup.conf')]:
        data = base64.b64encode((conf/source).read_bytes()).decode()
        check(g, f'mkdir -p {Path(dest).parent}; echo {data} | base64 -d > {dest}')
    check(g, 'systemd-tmpfiles --create /run/tmpfiles.d/zuno-dpkg-backup.conf; systemctl daemon-reload; '
          'systemctl start dpkg-db-backup.service')
    verify_backup(ui)


def candidate_paths():
    return (bulk.parent/'ZunoOS-dpkg-backup-1313-r1', reports.parents[1]/'dpkg-backup-1313-r1')


def fixed(arch, build, attempt, candidate=False):
    disk_root, evidence = candidate_paths() if candidate else (bulk, reports)
    system_version = '1.3.13' if candidate else '1.3.12'
    directory = disk_root / arch
    parent = str(directory / build / 'preview')
    version = dict(expected_slot='B', expected_version=system_version, memory_mib=1024)
    record = {}
    def files_snapshot(path):
        text = path.read_text()
        names = ['alternatives.tar.0','dpkg.arch.0','dpkg.status.0','dpkg.diversions.0','dpkg.statoverride.0']
        snapshots = {}
        for name in names:
            digest = re.findall(r'(?m)^([0-9a-f]{64})  '+re.escape(name)+r'\s*$',text)
            stat = re.findall(r'(?m)^'+re.escape(name)+r' (\d+ \d+ \d+ \d+)\s*$',text)
            require(len(digest)==2 and len(stat)==2 and digest[0]==digest[1] and stat[0]==stat[1],
                    'Repeat service run changed or omitted '+name)
            snapshots[name] = dict(sha256=digest[0], metadata=stat[0])
        return snapshots
    for phase in ('fixed','reboot','ordinary'):
        label = f'{phase}-{attempt}'
        def ordinary(ui):
            ui.event('SYSTEM_SNAPSHOT valid=1',lambda:ui.q.key('f12'))
            require(f"{system_version} | slot B" in ui.snap('desktop'), 'Desktop identity')
            ui.q.key('esc')
        setup = {'fixed':console, 'reboot':pressure['restore_boot'], 'ordinary':None}[phase]
        session['desktop']['exercise'](arch, 'desktop', label, parent, 'reboot', location=(disk_root,evidence),
            workflow=ordinary if phase=='ordinary' else verify_backup, qa_serial_setup=setup, **version)
        log = evidence / arch / label / 'boot.log'
        trace = log.read_text()
        require('reboot: Power down' in trace and 'HEALTH_FAILED' not in trace and
                not re.search(r'Failed to start [^\n]*dpkg-db-backup',trace), 'Unhealthy fixed boot')
        if phase != 'ordinary':
            snap = files_snapshot(log)
            if phase=='reboot':
                require(record['backups']==snap, 'Backup changed across reboot')
            record['backups'] = snap
        parent = label
    record['signed_base_slot_B'] = session['authenticated_slot_b_digest'](arch)
    artifact = directory/build/'artifacts/preview.squashfs'
    record['unsigned_preview_sha256'] = release['sha'](artifact)
    record['unsigned_preview_size'] = artifact.stat().st_size
    readback = session['retry']['rollback']['trial']['hash_root'](directory/(parent+'.qcow2'), directory, artifact.stat().st_size, 'B')
    require(readback['prefix_sha256']==record['unsigned_preview_sha256'], 'Booted preview payload')
    record['readback'] = readback
    out = evidence/arch/parent
    (out/'verified.json').write_text(json.dumps(record, indent=2)+'\n')
    print(arch,'verified backup, persistence and ordinary boot',flush=True)


def report(build, attempt):
    lines = ['ZunoOS 1.3.12 revision 2 | Debian package database backup',
             '9 December 2026', '',
             'Both signed baseline guests booted the authenticated B slot. Starting the Debian',
             'oneshot service failed with status 4. Its installed helper tried to create backup',
             'files under /var/backups on read-only SquashFS. Both tar and savelog were present.',
             '', 'The fix gives only this service a bind mount from /state/dpkg-backups to',
             '/var/backups. A tmpfiles entry creates the directory as root:root, mode 0700.',
             'The job depends on mounted state and tmpfiles setup. The ordinary root filesystem',
             'and package database remain read-only. The Debian timer, helper and rotation policy',
             'are retained. No new daemon or package is installed.', '']
    evidence = []
    for arch in release['arches']:
        top = reports/arch
        result = json.loads((top/f'ordinary-{attempt}'/'verified.json').read_bytes())
        expected = session['authenticated_slot_b_digest'](arch)
        require(result['signed_base_slot_B']==expected, 'Baseline identity')
        for label in ('baseline','live-1'):
            disk = bulk/arch/(label+'.qcow2')
            measured = session['retry']['rollback']['trial']['hash_root'](disk,bulk/arch,0,'B')
            require(measured['bytes']==2**30 and measured['partition_sha256']==expected, label+' identity')
        original = (top/'baseline/boot.log').read_text()
        require('ExecMainStatus=4' in original and 'Read-only file system' in original,'Journal diagnosis')
        require('BACKUP_VERIFIED' in (top/'live-1/boot.log').read_text(),'Live QA')
        first = (top/f'fixed-{attempt}/boot.log').read_text()
        size = re.search(r'(?m)^(\d+)\s+/state/dpkg-backups\s*$', first)[1]
        require('BACKUP_VERIFIED' in first and 'BACKUP_VERIFIED' in
                (top/f'reboot-{attempt}/boot.log').read_text(),'Persistent QA')
        lines += [f'{arch} QEMU   PASS', f'Signed B SHA-256  {expected}',
                  'Unsigned corrected SquashFS SHA-256  '+result['unsigned_preview_sha256'],
                  'Initial backup directory usage (du -sk)  '+size+' KiB',
                  'Primary database backup SHA-256  '+result['backups']['dpkg.status.0']['sha256'], '']
        for label in ('baseline','live-1',build,f'fixed-{attempt}',f'reboot-{attempt}',f'ordinary-{attempt}'):
            evidence.extend(p for p in (top/label).iterdir() if p.is_file())
    lines += ['On the signed B guest itself, the original failure was reproduced, then the two',
              'configuration files were applied under /run for the live test. The service succeeded.',
              'Independent full-slot readbacks confirmed that these tests kept the signed root intact.',
              '', 'On separate QA images rebuilt with those two files, the overdue daily timer created',
              'the first backup at boot. Checks compared status, arch, diversions and statoverride',
              'against dpkg, allowing empty placeholders for absent inputs. GNU tar verified the',
              'alternatives archive against the source, including a separate comparison of all names.',
              'A repeat run and a cold reboot preserved all five hashes, sizes, inode numbers and',
              'modification/change times. A third ordinary boot with diagnostic access removed reached',
              'the desktop and shut down cleanly. The booted root payload matched its build output.',
              '', 'Bulk QA images are in /Volumes/Seagate/ZunoOS-1312-r2-dpkg-backup/<arch>/'+build+
              '/artifacts/preview.squashfs. These are unsigned engineering images. The existing signed',
              'revision 2 release still has the original configuration. Shipping the fix requires a',
              'new offline-signed candidate and signed installation/update checks. Physical ARM64 is pending.',
              '', 'Recovery location: in signed rescue, unlock and mount the encrypted state partition.',
              'The backup files are under dpkg-backups/ at its root. This gate validates their contents',
              'and persistence; it did not replace a live package database.']
    patch = reports/'fix'
    patch.mkdir(exist_ok=True)
    for name in ['install.sh','state.conf','zuno-dpkg-backup.conf']:
        source = scripts.parent/'packaging/dpkg-backup'/name
        shutil.copyfile(source, patch/name)
        evidence.append(patch/name)
    for name in ['build-dpkg-backup-preview.sh','build-dpkg-backup-preview.py',Path(__file__).name]:
        shutil.copyfile(scripts/name, patch/name)
        evidence.append(patch/name)
    lines += ['', 'The final assembly run is build-3. Two earlier builder trials ended before',
              'producing a candidate; the harness was corrected to select the compiler boot disk',
              'explicitly and enter its tmpfs workspace after mounting it. Only build-3 was boot-tested.']
    doc = reports/'Verified-results.txt'
    doc.write_text('\n'.join(lines)+'\n')
    evidence.append(doc)
    sums = reports/'Evidence-SHA256SUMS'
    sums.write_text(''.join(f"{release['sha'](p)}  {p.relative_to(reports)}\n" for p in sorted(evidence)))
    subprocess.run(['shasum','-a','256','--quiet','-c',sums.name],cwd=reports,check=True)
    print(len(evidence),'evidence files verified')


if __name__ == '__main__':
    os.umask(0o077)
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('arch', choices=['amd64','arm64','report'])
    p.add_argument('label')
    p.add_argument('--build')
    p.add_argument('--candidate',action='store_true')
    args = p.parse_args()
    if args.arch == 'report':
        report(args.build,args.label)
    elif args.build:
        fixed(args.arch,args.build,args.label,args.candidate)
    else:
        run(args.arch,args.label)
