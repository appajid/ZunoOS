"""Exercise three real suspend/resume cycles on the signed revision 2 desktop."""
import argparse
import json
import os
from pathlib import Path
import re
import runpy
import subprocess
import time

from test_desktop import chord

scripts = Path(__file__).resolve().parent
pressure = runpy.run_path(str(scripts / 'check-1312-r2-pressure.py'))
session = pressure['session']
release, require = session['release'], session['require']
bulk = release['package'].parent / 'ZunoOS-1312-r2-suspend'
reports = release['evidence'] / 'repeated-suspend'
check = pressure['check']


def run(arch, attempt, *, version='1.3.12', candidate=release, location=None, fixture=None, parent=None, signed=None):
    disk_root, report_root = location or (bulk, reports)
    signed = signed or session['authenticated_slot_b_digest'](arch)
    label = f'cycles-{attempt}'
    folder = report_root / arch / label
    folder.parent.mkdir(parents=True, exist_ok=True)
    disk_dir = disk_root / arch
    disk_dir.mkdir(parents=True, exist_ok=True)
    fixture = fixture or pressure['bulk'] / arch / 'fixture-1.qcow2'
    info = json.loads(subprocess.check_output(['qemu-img', 'info', '--output=json', fixture]))
    parent = parent or session['bulk']/arch/'session-1.qcow2'
    require(Path(info['full-backing-filename']) == parent and not fixture.stat().st_mode & 0o222, 'Frozen fixture lineage')
    password = json.loads((scripts.parent/'config/c2-credentials.local.json').read_text())[arch]['login']
    cycles = []

    def workflow(ui):
        g, q = ui.guest, ui.q
        check(g, 'dmesg -n 7; mkdir /run/suspend-qa; cd /run/suspend-qa; '
              'cat /proc/sys/kernel/random/boot_id > boot; cat /run/zuno-login/active > session')
        for cycle in range(1, 4):
            # Home's last dock item opens Power. Its first control is Suspend.
            ui.event('FOCUS page=0 item=5', lambda: q.key('end'))
            ui.event('PAGE id=5', lambda: q.key('ret'))
            ui.event('FOCUS page=5 item=0', lambda: q.key('home'))
            ui.event('ACTIVATE page=5 item=0', lambda: q.key('ret'))
            for _ in range(3):
                q.key('right')
            check(g, 'cat /sys/power/suspend_stats/success > /run/suspend-qa/before')
            if arch == 'arm64':
                check(g, 'test -d /sys/firmware/efi; cd /sys/class/rtc/rtc0; grep -q pl031 name; '
                      'echo enabled > device/power/wakeup; echo 0 > wakealarm; echo +15 > wakealarm; test -s wakealarm')
            start = g.log.stat().st_size
            ui.event('CONTROL_REQUEST page=5', lambda: q.key('ret'))
            deadline = time.monotonic() + 60
            woke = False
            while time.monotonic() < deadline:
                state = q.execute('query-status')['status']
                if arch == 'amd64' and state == 'suspended' and not woke:
                    q.execute('system_wakeup')
                    woke = True
                trace = g.log.read_bytes()[start:]
                if b'PM: suspend exit' in trace:
                    break
                time.sleep(.25)
            markers = [b'LOCK_MAPPED', b'ZUNO_ALPHA_SLEEP_LOCK_CONFIRMED', b'PM: suspend entry', b'PM: suspend exit']
            positions = [trace.find(mark) for mark in markers]
            require(all(i >= 0 for i in positions) and positions == sorted(positions), f'Lock and PM sequence {positions}')
            require(arch != 'amd64' or woke, 'x86 QMP wake')
            check(g, 'cd /run/suspend-qa; test "$(cat /sys/power/suspend_stats/success)" -eq "$(( $(cat before) + 1 ))"; '
                  'cmp boot /proc/sys/kernel/random/boot_id; cmp session /run/zuno-login/active')
            if arch == 'arm64':
                check(g, 'irq=$(cat /sys/power/pm_wakeup_irq); test -n "$irq"; grep -E "^[ ]*$irq:.*rtc" /proc/interrupts')
            ui.type_text('wrong123')
            ui.event('AUTH_DENIED', lambda: q.key('ret'))
            require(b'LOGIN_ACTIVE' not in g.log.read_bytes()[start:], 'Locked until correct password')
            if cycle == 1:
                ui.snap('locked-after-wake')
            q.key('esc')
            ui.type_text(password)
            ui.event('LOGIN_ACTIVE', lambda: q.key('ret'))
            g.wait('ZUNO_A22 FADE_IN_COMPLETE', timeout=60)
            ui.event('PAGE id=1', lambda: chord(q, 'ctrl', '1'))
            q.key('esc')  # Files returns to Home silently. The next End key verifies dock focus.
            mode = re.search(rb'PM: suspend entry \(([^)]+)\)', trace).group(1).decode()
            cycles.append(dict(cycle=cycle, sleep_mode=mode, wake='QMP' if woke else 'RTC IRQ',
                               locked_before_sleep=True, refused_wrong_password=True, same_session=True))
            print(arch, 'verified cycle', cycle, mode, flush=True)

    session['desktop']['exercise'](arch, 'desktop', label, str(fixture.with_suffix('')), 'reboot',
        location=(disk_root,report_root), workflow=workflow, expected_slot='B', expected_version=version,
        memory_mib=1024, qa_serial_setup=pressure['restore_boot'])
    log = (folder/'boot.log').read_text()
    pids = re.findall(r'start-weston\[(\d+)\]: ZUNO_M8 LOGIN_ACTIVE', log)
    require(len(pids)==4 and len(set(pids))==1 and log.count('ZUNO_M8 AUTH_DENIED')==3, 'Single session')
    require(log.count('GRUB_SELECT slot=B')==1 and 'HEALTH_FAILED' not in log and 'reboot: Power down' in log, 'Boot health')
    root = session['retry']['rollback']['trial']['hash_root'](disk_dir/(label+'.qcow2'),disk_dir,0,'B')
    require(root['bytes']==2**30 and root['partition_sha256']==signed, 'Signed root B')
    result = dict(architecture=arch, slot_B_sha256=signed, cycles=cycles,
                  version=version, index_sha256=candidate['sha'](candidate['package']/'release-index.json'))
    (folder/'result.json').write_text(json.dumps(result, indent=2)+'\n')


def normal_boot(arch, attempt, *, version='1.3.12', location=None):
    disk_root, report_root = location or (bulk, reports)
    parent = f'cycles-{attempt}'
    label = f'cold-{attempt}'
    source = report_root/arch/parent/'result.json'
    result = json.loads(source.read_bytes())
    require(len(result['cycles']) == 3, 'Expected completed suspend gate')

    def details(ui):
        ui.event('SYSTEM_SNAPSHOT valid=1', lambda: ui.q.key('f12'))
        require(f'version={version} slot=B' in ui.guest.wait('\n').decode(), 'Signed slot after cold start')
        require(f'{version} | slot B' in ui.snap('system'), 'Visible slot after cold start')
        ui.q.key('esc')

    session['desktop']['exercise'](arch, 'desktop', label, parent, 'reboot', location=(disk_root,report_root),
        workflow=details, expected_slot='B', expected_version=version, memory_mib=1024)
    log = (report_root/arch/label/'boot.log').read_text()
    require('systemd.debug_shell=' not in log and 'HEALTH_FAILED' not in log and
            log.count('GRUB_SELECT slot=B')==1 and 'reboot: Power down' in log, 'Ordinary cold start')
    print(arch, 'passed ordinary cold boot after suspend series', flush=True)


def summarize(attempt):
    files = []
    lines = ['ZunoOS Managed Alpha 1.3.12 revision 2', 'Beta readiness gate: repeated suspend and wake',
             '', 'QEMU on signed slot B, two vCPUs and 1 GiB of RAM per guest.', '']
    for arch in release['arches']:
        folder = reports / arch / f'cycles-{attempt}'
        result = json.loads((folder/'result.json').read_bytes())
        cycles = result['cycles']
        require([row['cycle'] for row in cycles] == [1,2,3], 'Three consecutive cycles')
        modes = {row['sleep_mode'] for row in cycles}
        require(modes == ({'deep'} if arch=='amd64' else {'s2idle'}), 'Expected kernel sleep mode')
        cold = reports / arch / f'cold-{attempt}'
        require('1.3.12 | slot B' in (cold/'system.txt').read_text(), 'Ordinary cold boot evidence')
        lines += [f"{arch}   PASS   3/3   {cycles[0]['sleep_mode']}   wake via {cycles[0]['wake']}",
                  'Full signed slot B SHA-256  '+result['slot_B_sha256'], '']
        files.extend(p for d in (folder,cold) for p in d.iterdir() if p.is_file())
    lines += ['In each cycle the desktop Power control requested suspend. The lock screen mapped and',
              'the sleep guard acknowledged it before kernel suspend entry. Each wake incremented',
              'the kernel suspend-success count once. The boot ID and session generation persisted.',
              'The lock refused an incorrect password. The correct password reopened the same',
              'desktop process, and the user could open Files and navigate back to the dock.',
              '', 'The x86-64 BIOS guest entered deep sleep and woke through the QEMU monitor.',
              'The ARM64 UEFI guest entered s2idle and woke from a programmed PL031 RTC interrupt.',
              'A temporary QA serial console supplied instrumentation. Boot configuration was restored',
              'before login. Both guests also cold booted normally, displayed 1.3.12 | slot B and',
              'shut down cleanly. Both full 1 GiB root partitions matched the CMS-authenticated inventory.',
              '', 'The first harness attempt waited for a Home event that Files does not emit on Escape.',
              'The corrected test verifies Home using dock focus. Attempt 2 supplies the gate evidence.',
              'VM overlays were stored on Seagate. Evidence is on Macintosh HD2.',
              'Physical ARM64 testing and overall Beta admission remain pending.',
              '', 'Release-index SHA-256  '+result['index_sha256']]
    report = reports / 'Verified-results.txt'
    report.write_text('\n'.join(lines)+'\n')
    files.append(report)
    manifest = reports/'Evidence-SHA256SUMS'
    manifest.write_text(''.join(f"{release['sha'](p)}  {p.relative_to(reports)}\n" for p in sorted(files)))
    subprocess.run(['shasum','-a','256','--quiet','-c',manifest.name],cwd=reports,check=True)
    print(f'{len(files)} evidence files verified')


if __name__ == '__main__':
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('arch', choices=['amd64','arm64','summarize'])
    parser.add_argument('attempt', type=int)
    parser.add_argument('--cold', action='store_true')
    args = parser.parse_args()
    if args.arch == 'summarize':
        summarize(args.attempt)
    elif args.cold:
        normal_boot(args.arch, args.attempt)
    else:
        run(args.arch, args.attempt)
