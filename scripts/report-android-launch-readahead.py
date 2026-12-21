"""Reconcile the r6 cold-boot measurements with the saved installation."""
import json
from pathlib import Path
import re
import runpy
from statistics import median
import subprocess

previous = runpy.run_path(str(Path(__file__).with_name('report-android-four-vcpu.py')))
build = previous['build']
out = build / 'android-cold-launch-r6'
old = previous['out']
audit = previous['audit']
audit.__globals__['out'] = out
sha = previous['sha']


def main():
    historical = [previous['verify']('amd64', f'compiled-{i}', old) for i in (1, 2, 3)]
    target = median(r['verified_window_s'] for r in historical)
    assert target == 104.52
    rows = []
    labels = ['control-1','readahead-1','readahead-2','control-2','readahead-3']
    extra_ready = (out/'amd64/boot-art-3/pass.json').is_file()
    if extra_ready:
        labels += ['boot-art-1','boot-art-2','boot-art-3']
    for label in ('control-3','control-3-retry'):
        if (out/'amd64'/label/'pass.json').is_file():
            labels.append(label)
    for label in labels:
        extra = label.startswith('boot-art')
        candidate = extra or label.startswith('readahead')
        folder = out/'amd64'/label
        row = audit('amd64', label)
        assert row['image'] == ('cold-r13' if extra else 'cold-r12' if candidate else 'cold-r11')
        receipt = json.loads((folder/'pass.json').read_bytes())
        assert receipt['art_cache_present_before_click'] and receipt['art_speed_verified']
        serial = (folder/'desktop.serial.log').read_text(errors='replace')
        assert 'ZUNO_ANDROID_ART_PACKAGE ' not in serial
        chain = json.loads(subprocess.check_output(['qemu-img','info','--backing-chain','--output=json',
                                                  str(folder.with_suffix('.qcow2'))]))
        paths = [Path(img['filename']).resolve() for img in chain]
        assert paths[1] == (folder.parent/(label+'-slot.qcow2')).resolve()
        assert paths[2] == ((out if extra else old)/'amd64/art-prepare.qcow2').resolve()
        assert (old/'amd64/art-prepare.qcow2').resolve() in paths
        assert (build/'guided-apk-r1/amd64/pad-4.qcow2').resolve() in paths
        assert all(not img.get('snapshots') for img in chain)
        markers = re.findall(r'ZUNO_ANDROID_LAUNCH_READAHEAD advised_bytes=(\d+)',serial)
        if candidate:
            assert len(markers) == 1 and 0 < int(markers[0]) <= 64 * 1024**2
            row['readahead_bytes_advised'] = int(markers[0])
            assert serial.index('ZUNO_GUIDED APK_ICON') < serial.index('ZUNO_ANDROID_LAUNCH_READAHEAD') < serial.index('ZUNO_APK_LAUNCHED')
        else:
            assert not markers
        rows.append(row)
    arm = audit('arm64','tablet-1')
    assert len({r['boot_id'] for r in rows + [arm] + historical}) == len(rows) + 4
    read_times = [r['verified_window_s'] for r in rows if r['image']=='cold-r12']
    image = 'cold-r13' if extra_ready else 'cold-r12'
    current = [r for r in rows if r['image']==image]
    control = [r for r in rows if r['image']=='cold-r11']
    times = [r['verified_window_s'] for r in current]
    after = median(times)
    before = median(r['verified_window_s'] for r in control)
    passed = sum(t < target for t in times)
    pack = build/'android-cold-launch-r4/amd64/cold-r9/android.squashfs'
    assert sha(pack) == json.loads((old/'verified-results.json').read_bytes())['pack_sha256']
    root = out/'amd64'/image/'root.squashfs'
    assert sha(root) == current[0]['root_sha256'] == (root.parent/'root.sha256').read_text().split()[0]
    growth = root.stat().st_size - control[0]['root_bytes']
    report = ['ZunoOS Android cold startup and saved-note verification', '',
              f'Historical median {target:.2f} s. Fresh control median {before:.3f} s. Candidate median {after:.2f} s.',
              f'{passed}/{len(times)} candidate runs below {target:.2f} s. Median improvement versus historical baseline {target-after:.2f} s ({100*(target-after)/target:.1f}%). Median improvement versus fresh control {before-after:.3f} s.',
              '', 'Run | image | click to verified window, seconds | guest time to tablet resize, seconds | app width × height, dp']
    for r in rows + [arm]:
        dp = r['app_dp']
        report.append(f"{r['arch']} {r['label']} | {r['image']} | {r['verified_window_s']:.2f} | {r['tablet_launch_s']:.2f} | {dp['width']} × {dp['height']}")
    report += ['', 'Measurement',
               'The host timer ran from an actual desktop icon click until the harness confirmed the foreground Notepad activity, landscape app configuration and visible desktop surface. Opening the saved note was a separate check after the timer.',
               'Each x86-64 trial started a new Q35 TCG guest with four vCPUs and 4096 MiB. Android was stopped and system_server absent before the click. Every trial used an independent writable overlay descended from the same original encrypted installation. Each candidate series reused one powered-off prepared disk. No guest memory snapshot was restored. Serial runs shared the host filesystem cache. The original encrypted state UUID, APK digest and signed-in desktop path were checked.',
               'Both control and candidate used the same authenticated Android pack, default TCG cache and prior ART speed compilation of System UI, launcher and Notepad. The ZunoOS compilation service did not compile packages during measured boots. Both refused a damaged test block and released the live dm-verity mapping on exit.',
               '', 'Startup changes',
               'On a returning x86-64 QEMU icon launch a short-lived helper requests bounded read-ahead of encrypted ART and authenticated Android framework files, while the container starts. The launcher waits for user unlock inside the container and reuses the foreground task ID for tablet resize. It retains the installed APK digest check, container thaw and framework service checks.',
               f'Each candidate run requested {", ".join(str(r["readahead_bytes_advised"]) for r in current)} bytes of page-cache advice. These are advisory byte counts. Actual disk traffic was not measured. The read-ahead helper exits after issuing the requests and adds no persistent cache.',
               f'Candidate root {root.stat().st_size:,} bytes ({growth:+,} bytes versus control). Optional Android pack {pack.stat().st_size:,} bytes, same SHA-256 as the previous baseline. This is an unsigned engineering image.',
               '', 'Saved-note verification',
               f"Notepad reopened the original text {current[0]['note']} on x86-64 and {arm['note']} on ARM64. In both guests the text appeared in the list and adjacent editor. The checks reconciled UI XML, screenshot and serial hashes, original APK identity and encrypted-state UUID. ARM64 used its existing cold-r3 image on two vCPUs and 3072 MiB under HVF. Physical ARM64 testing is pending.",
               '', 'Reproduction',
               'Run scripts/test-guided-apk.py amd64 NEW_LABEL reboot --benchmark --series 6 --parent pad-4 --vcpus 4 --candidate cold-r12 --prepared-state with Python. Select cold-r11 for the control. The preserved backing disk is android-cold-launch-r5/amd64/art-prepare.qcow2. Use arm64, cold-r3 and --parent pad-4 for the ARM64 saved installation, omitting --vcpus 4 and --prepared-state.',
               'Per-run directories contain the guest serial log, receipt, framework events, UI XML and screenshots. verified-results.json includes all trial IDs and image hashes.']
    data = dict(historical_seconds=target, historical_runs_seconds=[r['verified_window_s'] for r in historical],
                control_median_seconds=before,candidate_median_seconds=after,candidate_runs_under_target=passed,
                release_status='unsigned engineering candidate', physical_arm64='pending', root_growth_bytes=growth,
                root_sha256=sha(root), pack_sha256=sha(pack), runs=rows+[arm])
    if extra_ready:
        prepared = audit('amd64','art-prepare')
        receipt = json.loads((out/'amd64/art-prepare/pass.json').read_bytes())
        assert prepared['image'] == 'cold-r13' and receipt['art_prepared'] and receipt['art_speed_verified']
        assert not receipt['art_cache_present_before_click']
        prep=(out/'amd64/art-prepare/desktop.serial.log').read_text(errors='replace')
        def stamp(marker):
            return float(re.search(r'\[\s*([0-9.]+)\] prepare-android-art\[\d+\]: '+marker,prep)[1])
        seconds=stamp('ZUNO_ANDROID_ART_READY') - stamp('ZUNO_ANDROID_ART_STORAGE before')
        samples=[int(n) for n in re.findall(r'prepare-android-art\[\d+\]: (\d+)\s+/data/(?:dalvik-cache|app)\s*$',prep,re.M)]
        assert seconds>0 and len(samples)==4
        growth_kib=sum(samples[2:])-sum(samples[:2])
        prior_cost=json.loads((old/'verified-results.json').read_bytes())['art_directory_growth_kib']
        packages=['com.android.settings','com.android.phone','com.android.inputmethod.latin']
        events=(out/'amd64/control-1/android-process-starts.txt').read_text()
        for pkg in packages:
            assert events.index(','+pkg+',') < events.index(',com.farmerbb.notepad,')
            assert 'ZUNO_ANDROID_ART_PACKAGE '+pkg in prep
            for r in current:
                dex=(out/'amd64'/r['label']/'android-art-boot-packages.txt').read_text()
                assert re.search(r'\['+re.escape(pkg)+r'\]\s+path:[^\n]+\s+x86_64: \[status=speed\]',dex)
        data.update(candidate=image,preparation_seconds=seconds,extra_art_growth_kib=growth_kib,
                    preparation=prepared, total_art_growth_kib=prior_cost+growth_kib, read_ahead_only_median_seconds=median(read_times))
        report.extend(['','Additional one-time ART preparation',
            'The control logged Settings, the phone service and the Latin keyboard starting before Notepad. The second candidate compiled those three packages after installation or first launch. The original three compiled packages remain in use.',
            f'Additional preparation took {seconds:.2f} seconds. Android app and dalvik-cache directories grew by {growth_kib/1024:.2f} MiB beyond the previous prepared installation ({(growth_kib+prior_cost)/1024:.2f} MiB across both preparation stages). Three independent timed boots started from the resulting powered-off disk. The package manager reported speed for all six packages. The earlier read-ahead-only median was {median(read_times):.2f} seconds.',
            'For the extra compilation trial use cold-r13 with --prepare-art once on the older prepared installation, then cold-r13 with --prepared-state. The new backing disk is android-cold-launch-r6/amd64/art-prepare.qcow2.'])
    failed = out/'control-3.log'
    if failed.is_file() and 'TimeoutError:' in failed.read_text():
        assert 'a pidof com.farmerbb.notepad' in failed.read_text()
        data['incomplete_control']='control-3 timed out querying Android pidof after the app window closed'
        report.append('The first trailing control reopened the note and then timed out querying pidof inside Android after force-stop. It has no passing timing receipt. The revised teardown confirms the live app from Linux before force-stop and checks for its exit from the same namespace.')
    if len(control)==3:
        report.append(f"The previous image was rerun after the three candidate boots and took {control[-1]['verified_window_s']:.2f} seconds. The fresh control median includes all three control boots.")
    for name,contents in (('Verification.txt','\n'.join(report)+'\n'),('verified-results.json',json.dumps(data,indent=2)+'\n')):
        path = out/name
        path.write_text(contents)
        assert path.read_text() == contents
    print('\n'.join(report[:4]), flush=True)


if __name__ == '__main__':
    main()
