"""Reconcile QEMU cold boots, authenticated media and the original encrypted app state."""
from functools import lru_cache
import json
from pathlib import Path
import re
import runpy
import subprocess
from statistics import median

previous = runpy.run_path(str(Path(__file__).with_name('report-android-cold-launch.py')))
verify = previous['verify']
sha = lru_cache()(previous['sha'])
verify.__globals__['sha'] = sha
build = previous['BUILD']
out = build / 'android-cold-launch-r5'
media = out / 'amd64/cold-r10'
target = 114.57


def audit(arch, label, tcg_cache_mib=None):
    folder = out / arch / label
    row = verify(arch, label, out)
    receipt = json.loads((folder / 'pass.json').read_bytes())
    assert receipt['notepad']['installed_apk_digest_matched']
    if arch == 'amd64':
        profile = receipt['qemu_profile']
        assert profile == dict(cpus=4, memory_bytes=4*1024**3, readonly=True,
                               media_format='qcow2' if row['image'] == 'cold-r10' else 'raw')
        assert receipt['tcg_cache_mib_requested'] == tcg_cache_mib
        assert 'verity V' in receipt['read_verified_mapping'] and receipt['pack_mapping_released']
        assert 'ZUNO_GUEST_VERITY_REFUSED_DAMAGED_BLOCK' in (folder/'verity-refusal.txt').read_text()
        assert receipt['android_wait_for_wallpaper'] is False and receipt['waydroid_loaded_shipped_bytecode']
        row.update(qemu_profile=profile, host_qemu_rss_at_window_kib=receipt.get('host_qemu_rss_at_window_kib'))
    return row


def main():
    control = [audit('amd64',f'control-{i}') for i in (1,2)]
    prepared = audit('amd64','art-prepare')
    candidate = [audit('amd64',f'compiled-{i}') for i in (1,2,3)]
    exploratory = audit('amd64','native-1')
    arm = audit('arm64','tablet-1')
    rows = control + [prepared] + candidate + [exploratory,arm]
    assert len({r['boot_id'] for r in rows}) == len(rows)
    for r in [prepared,*candidate]:
        details = json.loads((out/'amd64'/r['label']/'pass.json').read_bytes())
        assert r['image'] == 'cold-r11' and details['art_speed_verified']
        assert details['art_cache_present_before_click'] == (r != prepared)
        if r == prepared:
            assert details['art_prepared']
        else:
            serial = (out/'amd64'/r['label']/'desktop.serial.log').read_text(errors='replace')
            assert 'ZUNO_ANDROID_ART_PACKAGE ' not in serial
            chain = json.loads(subprocess.check_output(['qemu-img','info','--backing-chain','--output=json',str(out/'amd64'/(r['label']+'.qcow2'))]))
            paths = [Path(img['filename']).resolve() for img in chain]
            assert (out/'amd64/art-prepare.qcow2').resolve() in paths
            assert (build/'guided-apk-r1/amd64/pad-4.qcow2').resolve() in paths
            assert all(not img.get('snapshots') for img in chain[:3])
    ref = [verify('amd64', f'product-wallpaper-{n}', build/'android-cold-launch-r3') for n in (1,2)]
    assert round(median(r['verified_window_s'] for r in ref),2) == target
    assert 'Images are identical' in (out/'disk-compare.log').read_text()
    assert 'No errors were found' in (out/'disk-check.log').read_text()
    assert 'TimeoutError' in (out/'native-2.log').read_text()
    prep = (out/'amd64/art-prepare/art-preparation.txt').read_text()
    serial = (out/'amd64/art-prepare/desktop.serial.log').read_text(errors='replace')
    def stamp(marker):
        return float(re.search(r'\[\s*([0-9.]+)\] prepare-android-art\[\d+\]: '+marker, serial)[1])
    prep_s = stamp('ZUNO_ANDROID_ART_READY') - stamp('ZUNO_ANDROID_ART_STORAGE before')
    assert 'Result=success' in prep and prep_s > 0
    disk_samples = [int(n) for n in re.findall(r'prepare-android-art\[\d+\]: (\d+)\s+/data/(?:dalvik-cache|app)\s*$', serial, re.M)]
    assert len(disk_samples) == 4
    growth_kib = sum(disk_samples[2:]) - sum(disk_samples[:2])
    for r in control:
        dex = (out/'amd64'/r['label']/'android-art.txt').read_text()
        for package in ('com.android.systemui','com.android.launcher3','com.farmerbb.notepad'):
            assert re.search(r'\['+re.escape(package)+r'\]\s+path:[^\n]+\s+x86_64: \[status=verify\]', dex)
    packed = build/'android-cold-launch-r4/amd64/cold-r9/android.squashfs'
    root = out/'amd64/cold-r11/root.squashfs'
    assert sha(root) == (root.parent/'root.sha256').read_text().split()[0]
    hashes = dict(line.split()[::-1] for line in (packed.parent/'artifacts.sha256').read_text().splitlines())
    assert sha(packed) == hashes[packed.name]
    times = [r['verified_window_s'] for r in candidate]
    current = median(times)
    control_median = median(r['verified_window_s'] for r in control)
    passed = sum(t < target for t in times)
    report = ['ZunoOS Android cold startup on four x86-64 vCPUs', '',
              f'Historical baseline {target:.2f} s. Fresh control median {control_median:.3f} s. Compiled candidate median {current:.2f} s.',
              f'{passed} of {len(times)} measured candidate boots finished below {target:.2f} s.',
              f'Historical median minus compiled candidate median: {target-current:.2f} s ({100*(target-current)/target:.1f}%). Matched-session control median minus candidate median: {control_median-current:.3f} s.',
              '', 'Run | image | host click to verified window (s) | guest click to tablet resize (s) | window (dp)']
    for r in rows:
        size = r['app_dp']
        report.append(f"{r['arch']} {r['label']} | {r['image']} | {r['verified_window_s']:.2f} | {r['tablet_launch_s']:.2f} | {size['width']} × {size['height']}")
    report += ['', 'Measurement',
               'The x86-64 Q35 TCG guests used four vCPUs, 4096 MiB, the default translation cache and a 1024 × 768 display. CPU count, memory and read-only disk type were queried through QMP. Each measurement used a fresh VM and a private overlay. Android was inactive and system_server absent at the click. Host file caches could persist. All timed VMs ran sequentially.',
               'The timer starts at the ZunoOS application icon click and includes verification of the foreground Notepad activity, landscape tablet configuration and visible desktop surface. The separate saved-note check opens the note after the timer ends.',
               'Both control boots used the original compressed dm-verity media. The second started from the first control’s powered-off disk, giving it an extra ordinary Android boot. The candidate boots started from independent disk overlays over the same powered-off prepared installation. The preparation boot is excluded from their median.',
               '', 'Android compilation',
               'In the original installation, Android reported verify for System UI, the Android launcher and Notepad. The new desktop maintenance service asks Android Package Manager to compile those three packages with the speed filter. It submits work after installation or an existing app launch, while the desktop session is active. A completion marker keyed to the pack and policy is written after all three packages report the expected compiler status. Installation clears the marker for that policy.',
               f'One-time preparation from the first cache measurement through verified completion took {prep_s:.2f} s on this emulator. Each measured reboot confirmed its completion marker before clicking and the speed compiler status after opening the note. The Android pack is {packed.stat().st_size:,} bytes. The OS root is {root.stat().st_size:,} bytes ({root.stat().st_size-control[0]["root_bytes"]:+,} bytes). The two Android data directories grew by {growth_kib/1024:.2f} MiB during preparation.',
               'The candidate still verifies the installed APK. The real Android mount reported a valid dm-verity mapping that was released at shutdown. The guest refused a damaged test block.',
               '', 'Alternate media experiment',
               f'A read-only host-compressed QCOW2 version passed full decoded-image comparison and QEMU image checks. Its first verified click took {exploratory["verified_window_s"]:.2f} s. The next trial timed out retrieving the Android window configuration and has no passing receipt. The trial series stopped there. The compiled image uses the original compact pack.',
               '', 'Saved notes',
               f'Notepad 3.0.6 reopened {candidate[0]["note"]} on x86-64 and {arm["note"]} on ARM64. On both architectures the original text appeared in the list and adjacent editor. The report reconciled the APK digest, encrypted state UUID, UI XML, screenshot digests and serial log for every passing boot.',
               'ARM64 used its existing cold-r3 image, two vCPUs and 3072 MiB under HVF. Physical ARM64 testing is pending. This is an unsigned engineering candidate.',
               '', 'Reproduction',
               'Run python3 scripts/test-guided-apk.py amd64 NEW_LABEL reboot --benchmark --series 5 --parent pad-4 --vcpus 4 --candidate cold-r11 --prepared-state from the source checkout. The preserved preparation backing disk is amd64/art-prepare.qcow2. ARM64 uses --candidate cold-r3 and the existing saved installation.']
    data = dict(historical_seconds=target,control_median_seconds=control_median,candidate_median_seconds=current,
                candidate_runs_under_target=passed,candidate_runs=len(times),preparation_seconds=prep_s,art_directory_growth_kib=growth_kib,physical_arm64='pending',
                root_sha256=sha(root),pack_sha256=sha(packed),runs=rows)
    (out/'verified-results.json').write_text(json.dumps(data,indent=2)+'\n')
    (out/'Verification.txt').write_text('\n'.join(report)+'\n')
    print('\n'.join(report[:4]))


if __name__ == '__main__':
    main()
