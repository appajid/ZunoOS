"""Qualify five consecutive ordinary cold boots on the confirmed revision 2 installation."""
import argparse
import json
import os
from pathlib import Path
import re
import runpy
import statistics
import subprocess
import time

from boot_stage_trace import trace_boot
from test_desktop import chord

scripts = Path(__file__).resolve().parent
native = runpy.run_path(str(scripts/'check-1312-r2-files.py'))
session = native['session']
release, require = session['release'], session['require']
bulk = release['package'].parent/'ZunoOS-1312-r2-cold-boots'
reports = release['evidence']/'consecutive-cold-boots'
cycles = 5


def run(arch, attempt, *, version='1.3.12', candidate=release, location=None, source=None, expected=None, payload_bytes=0):
    disk_root, report_root = location or (bulk, reports)
    expected = expected or session['authenticated_slot_b_digest'](arch)
    directory = disk_root/arch
    directory.mkdir(parents=True, exist_ok=True)
    folder = report_root/arch/f'series-{attempt}'
    folder.mkdir(parents=True)
    # Continue the installation that holds the restored willow.txt note.
    parent = str(source or native['bulk']/arch/'reopen-2')
    for cycle in range(1, cycles+1):
        sample = {'cycle': cycle}
        label = f'series-{attempt}/boot-{cycle}'
        out = report_root/arch/label
        (directory/f'series-{attempt}').mkdir(exist_ok=True)

        def workflow(ui):
            timeline['key_sent'] = ui.guest.unlock_sent_monotonic
            start = time.monotonic()
            ui.event('FOCUS page=0 item=5', lambda: ui.q.key('end'))
            sample['home_ack_s'] = round(time.monotonic()-start, 3)
            native['show_files'](ui)
            name = native['restored']
            chord(ui.q,'ctrl','f')
            ui.event(f'SEARCH bytes={len(name)} matches=1', lambda: ui.type_text(name))
            ui.q.key('ret')
            ui.event(f"DOCUMENT_OPEN bytes={len(native['original'])}", lambda: ui.q.key('ret'))
            native['check_preview'](ui, native['original'], 'restored-note')
            ui.q.key('esc')
            ui.q.key('esc')

        with trace_boot(out/'boot.log') as timeline:
            session['desktop']['exercise'](arch,'desktop',label,parent,'reboot',location=(disk_root,report_root),
                        workflow=workflow,expected_slot='B',expected_version=version,memory_mib=1024)
        sample.update(timeline)
        log = (out/'boot.log').read_text()
        for marker in ('GRUB_SELECT slot=', 'GRUB_SELECT slot=B','ZUNO_M8 GREETER_FRAME',
                       'ZUNO_M8 LOGIN_ACTIVE',f'ZUNO_M9 HEALTHY slot=B version={version}',
                       'reboot: Power down'):
            require(log.count(marker)==1, 'Unexpected number of boot events: '+marker)
        require(all(word not in log for word in ('HEALTH_FAILED', 'Kernel panic', 'oom-kill:', 'AUTH_DENIED',
                'SESSION_LOGOUT','systemd.debug_shell=')), 'Unexpected boot interruption')
        greeter = re.search(r'GREETER_FRAME mono=([\d.]+)', log)
        require(greeter is not None, 'Missing guest monotonic greeter timestamp')
        sample['kernel_to_greeter_s'] = float(greeter[1])
        (out/'timings.json').write_text(json.dumps(sample,indent=2)+'\n')
        print(arch, cycle, 'greeter seconds', sample['kernel_to_greeter_s'], flush=True)
        parent = label
    root = session['retry']['rollback']['trial']['hash_root'](directory/(parent+'.qcow2'),directory,payload_bytes,'B')
    require(root['bytes']==2**30 and root['partition_sha256']==expected,'Final signed slot readback')
    (folder/'signed-identity.json').write_text(json.dumps({
        'index_sha256':candidate['sha'](candidate['package']/'release-index.json'),
        'slot_B_sha256':expected,'bytes':root['bytes']},indent=2)+'\n')
    return root


def summarize(attempt, *, reports=reports, label='1.3.12 revision 2', references=None, date='9 December 2026'):
    files = []
    lines = [f'Signed ZunoOS {label}', 'Beta readiness gate — consecutive cold boots and first desktop input',
             '', date, '', 'Architecture   Boots   Kernel to greeter in seconds (min / median / max)   Slowest Home acknowledgement']
    detail = ['', 'Individual boots', 'Architecture    Cycle    Kernel to greeter (s)    Home acknowledgement (s)']
    for arch in release['arches']:
        folder = reports/arch/f'series-{attempt}'
        identity = json.loads((folder/'signed-identity.json').read_bytes())
        reference = references[arch] if references is not None else session['authenticated_slot_b_digest'](arch)
        require(identity['slot_B_sha256'] == reference, 'Signed identity')
        rows = [json.loads((folder/f'boot-{n}/timings.json').read_bytes()) for n in range(1,cycles+1)]
        require([r['cycle'] for r in rows]==list(range(1,cycles+1)), 'Complete consecutive series')
        for row in rows:
            trace = (folder/f"boot-{row['cycle']}"/'boot.log').read_text()
            require('frame=1 rust_ipc=1 persistent_data=1 root_ro=1 builtin_verified=true' in trace,
                    'Incomplete signed boot health')
            detail.append(f"{arch:8}         {row['cycle']}            {row['kernel_to_greeter_s']:.2f}                    {row['home_ack_s']:.3f}")
        times = [r['kernel_to_greeter_s'] for r in rows]
        lines.append(f"{arch:8}       {len(rows)}/5     {min(times):.2f} / {statistics.median(times):.2f} / {max(times):.2f}                      {max(r['home_ack_s'] for r in rows):.3f} s")
        files.extend(p for p in folder.rglob('*') if p.is_file())
    lines.extend(detail)
    lines.extend(['', 'Each guest used two vCPUs, 1 GiB of RAM, a 1024x768 display and no virtual NIC.',
                  'x86-64 used BIOS and TCG. ARM64 used UEFI and HVF. The series ran concurrently.',
                  'Each fresh QEMU process booted from the disk state left by the preceding orderly power-off.',
                  'All ten boots unlocked encrypted storage, selected healthy read-only slot B, accepted',
                  'graphical login and responded to the first End key on Home. Files then reopened the',
                  'previously restored willow.txt and its preview showed “Amber leaves in autumn”.',
                  'The complete 1 GiB slot B on each final disk matched the CMS-authenticated inventory.',
                  '', 'Greeter time uses the guest monotonic clock since kernel start, including automated',
                  'disk unlock. Firmware time is excluded. The Home measurement is host elapsed time',
                  'from sending the first key after login fade-in through observing its focus acknowledgement.',
                  'It includes test input delivery and log polling. These are measurements on this QEMU host.',
                  'The host disk cache was not flushed. The sample covers five boots per architecture.',
                  '', 'Disposable disks were on Seagate. Evidence is on Macintosh HD2.',
                  'Overall Beta admission and physical ARM64 testing remain open.'])
    report = reports/'Verified-results.txt'
    report.write_text('\n'.join(lines)+'\n')
    files.append(report)
    sums = reports/'Evidence-SHA256SUMS'
    sums.write_text(''.join(f"{release['sha'](p)}  {p.relative_to(reports)}\n" for p in sorted(files)))
    subprocess.run(['shasum','-a','256','--quiet','-c',sums.name],cwd=reports,check=True)
    print(f'{len(files)} evidence files verified')


if __name__ == '__main__':
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('arch',choices=['amd64','arm64','summarize'])
    parser.add_argument('attempt',type=int)
    args = parser.parse_args()
    if args.arch=='summarize':
        summarize(args.attempt)
    else:
        run(args.arch,args.attempt)
