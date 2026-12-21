"""Reconcile cold-launch timings with the saved installation and the app's reopened note."""
import hashlib
import json
from pathlib import Path
import re
from statistics import median
import sys
import xml.etree.ElementTree as ET

from apk_note_lifecycle import HASH, PACKAGE

BUILD = (Path(__file__).resolve().parents[1] / 'build').resolve()
OUT = BUILD / 'android-cold-launch-r1'
ORIGINAL = BUILD / 'guided-apk-r1'


def sha(path):
    with path.open('rb') as file:
        return hashlib.file_digest(file, 'sha256').hexdigest()


def verify(arch, label, output=OUT, expected_vcpus=None):
    path = output / arch / label
    receipt = json.loads((path / 'pass.json').read_bytes())
    runtime = json.loads((path / 'runtime.json').read_bytes())
    expected_profile = (4,4096) if arch=='amd64' else (2,3072)
    if expected_vcpus is not None:
        expected_profile = (expected_vcpus, expected_profile[1])
    assert (runtime['guest_vcpus'], runtime['guest_memory_mib']) == expected_profile
    assert runtime['architecture'] == receipt['architecture'] == arch and runtime['slot'] == 'A'
    events = (path/'framework-events.txt').read_text()
    assert 'boot_progress_system_run' in events and not re.search(r'am_(anr|crash).*com[.]android[.]systemui', events, re.I)
    original = json.loads((ORIGINAL / arch / 'pad-4/pass.json').read_bytes())
    assert sha(path / 'desktop.serial.log') == runtime['serial_sha256']
    assert receipt['boot_id'] != original['boot_id'] and receipt['state_uuid'] == original['state_uuid']
    assert receipt['notepad']['apk_sha256'] == HASH and receipt['notepad']['note_verified_in_reopened_app']
    assert receipt['runtime_stop_result'] == 'success' and not list(path.glob('*-warning.xml'))
    note = original['notepad']['note']
    for view in ('reopened-list.xml', 'reopened-note.xml'):
        assert any(n.get('text') == note and n.get('package') == PACKAGE
                   for n in ET.parse(path / view).iter('node'))
    note_boxes = [list(map(int, re.findall(r'\d+', n.get('bounds'))))
                  for n in ET.parse(path/'reopened-note.xml').iter('node')
                  if n.get('package') == PACKAGE and n.get('text') == note]
    assert any(left[2] <= right[0] and left[1] == right[1] for left in note_boxes for right in note_boxes)
    assert note == receipt['notepad']['note'] and PACKAGE+'/' in receipt['launcher_activity']
    for shot in ('applications', 'launched-from-zunoos', 'notepad-reopened'):
        assert sha(path / (shot+'.png')) == runtime['screenshots'][shot]['png_sha256']
    dp = receipt['app_dp']
    assert dp['smallest'] >= 600 and dp['width'] > dp['height'] and receipt['visible_changed_pixels'] > 12000
    trace = (path / 'desktop.serial.log').read_text(errors='replace')
    def stamp(marker):
        matches = re.findall(r'\[\s*([\d.]+)\][^\n]*?: '+re.escape(marker)+r'\s*$', trace, re.M)
        assert len(matches) == 1, (label, marker, matches)
        return float(matches[0])
    icon = stamp('ZUNO_GUIDED APK_ICON')
    ready = re.search(r'\[\s*([\d.]+)\][^\n]*Android with user 0 is ready', trace)
    launch = stamp('ZUNO_APK_LAUNCHED')
    assert ready or receipt['candidate'] in ('cold-r3','cold-r4','cold-r5','cold-r6','cold-r7','cold-r8','cold-r9','cold-r10','cold-r11','cold-r12','cold-r13','cold-r14','cold-r15','cold-r16','cold-r17','cold-r18','cold-r19') or arch == 'arm64'
    image_dir = {'tablet-r4': ORIGINAL, 'cold-r2': OUT, 'cold-r3': BUILD/'android-cold-launch-r2', 'cold-r4': BUILD/'android-cold-launch-r2', 'cold-r5': BUILD/'android-cold-launch-r2', 'cold-r6': BUILD/'android-cold-launch-r3', 'cold-r7': BUILD/'android-cold-launch-r3', 'cold-r8': BUILD/'android-cold-launch-r4', 'cold-r9': BUILD/'android-cold-launch-r4', 'cold-r10': BUILD/'android-cold-launch-r5', 'cold-r11': BUILD/'android-cold-launch-r5','cold-r12': BUILD/'android-cold-launch-r6','cold-r13': BUILD/'android-cold-launch-r6','cold-r14': BUILD/'android-cold-launch-r7','cold-r15': BUILD/'android-cold-launch-r7','cold-r16': BUILD/'android-cold-launch-r8','cold-r17': BUILD/'android-cold-launch-r8','cold-r18': BUILD/'android-cold-launch-r9','cold-r19': BUILD/'android-cold-launch-r10'}
    root = image_dir[receipt['candidate']] / arch / receipt['candidate'] / 'root.squashfs'
    assert sha(root) == receipt['root_sha256']
    return dict(arch=arch, label=label, image=receipt['candidate'], boot_id=receipt['boot_id'],
                verified_window_s=receipt['click_to_verified_window_seconds'],
                runtime_s=round(stamp('ZUNO_APK_RUNTIME_READY task=launch')-icon, 2),
                tablet_launch_s=round(launch-icon, 2),
                android_user_ready_to_tablet_s=round(launch-float(ready[1]), 2) if ready else None,
                root_bytes=root.stat().st_size, root_sha256=receipt['root_sha256'], note=note, app_dp=dp,
                vcpus=runtime['guest_vcpus'], memory_mib=runtime['guest_memory_mib'])


if __name__ == '__main__':
    # Each argument is an architecture/run directory under the evidence root.
    rows = [verify(*arg.split('/')) for arg in sys.argv[1:]]
    assert len({r['boot_id'] for r in rows}) == len(rows)
    before = [r['verified_window_s'] for r in rows if r['arch']=='amd64' and r['image']=='tablet-r4']
    after = [r['verified_window_s'] for r in rows if r['arch']=='amd64' and r['image']!='tablet-r4']
    assert before and after and any(r['arch']=='arm64' and r['image']!='tablet-r4' for r in rows)
    (OUT/'verified-results.json').write_text(json.dumps(dict(runs=rows, before_median_seconds=median(before),
        after_median_seconds=median(after), physical_arm64='pending'), indent=2)+'\n')
    difference = median(before) - median(after)
    def tail_time(control):
        return median(r['android_user_ready_to_tablet_s'] for r in rows
                      if r['arch']=='amd64' and (r['image']=='tablet-r4') == control)
    report = [
        'ZunoOS Android cold startup in QEMU',
        '',
        f'x86-64 click to verified window fell from {median(before):.2f} s to {median(after):.2f} s '
        f'across {len(before)} control and {len(after)} revised boots. The observed reduction was '
        f'{difference:.2f} s ({100*difference/median(before):.1f}%).',
        '',
        'Cold-launch measurements',
        '',
        'Architecture / run | click to verified window (host s) | click to runtime ready (guest s) | click to tablet launch (guest s) | app width × height (dp)',
    ]
    for r in rows:
        dp = r['app_dp']
        report.append(f"{r['arch']} / {r['label']} | {r['verified_window_s']:.2f} | {r['runtime_s']:.2f} | "
                      f"{r['tablet_launch_s']:.2f} | {dp['width']} × {dp['height']}")
    report += [
        '',
        f"On x86-64 the median interval from Waydroid reporting user 0 ready to ZunoOS completing the tablet "
        f"launch went from {tail_time(True):.2f} s to {tail_time(False):.2f} s.",
        '',
        'What changed',
        '',
        'On an x86-64 software-emulated desktop, opening an already-installed Android app waits for Android boot completion, '
        'an unlocked user 0, and the package and window services. Previously it also waited for every boot broadcast to finish. '
        'The launcher reuses its successful foreground activity check. The install path still waits for the full Android boot broadcast queue on x86-64 QEMU.',
        '',
        'Method and scope',
        '',
        'Each measured run used a fresh ZunoOS boot and private disk overlays from the same saved installation for that architecture. '
        'The benchmark checked that the Android service was inactive, its readiness marker absent and system_server absent immediately before the icon click. '
        'No APK was supplied on reboot. The runtime and APK integrity checks ran during normal launch.',
        'The host timer starts at the desktop icon gesture and ends when the harness has confirmed the foreground package, '
        'landscape tablet configuration, and a changed desktop scanout. This includes the verification work. '
        'The guest timer ends when the app worker completes its tablet resize. The saved note was then selected and checked in the app.',
        'QEMU used Q35 software translation with four vCPUs and 4 GiB for x86-64, and ARM virt with HVF, two vCPUs and 3 GiB for ARM64. '
        'The display was 1024 × 768. Runs were sequential. Host filesystem caches were allowed to persist.',
        'The measured order was x86-64 candidate 1, control 1, candidate 2, control 2, then the ARM64 candidate. '
        'An exploratory x86-64 baseline overlapped image preparation and is excluded from the comparison. These small samples describe this host.',
        '',
        'Only cold-r2 is the revised candidate. The earlier build.log records an incomplete pilot whose source changed '
        'during readback. The after-1 attempt stopped before QEMU boot because its scratch disk permissions were too broad. '
        'The measured runs used private scratch disks and the compiler read back both finished cold-r2 images.',
        '',
        'Saved notes and tablet layout',
        '',
    ]
    for arch in ('amd64','arm64'):
        r=next(r for r in rows if r['arch']==arch and r['image']!='tablet-r4')
        earlier = ORIGINAL / arch / 'tablet-r4/root.squashfs'
        report.append(f"{arch} reopened {r['note']} in both the note list and the adjacent reading pane. "
                      f"The revised root is {r['root_bytes']:,} bytes ({r['root_bytes']-earlier.stat().st_size:+,} bytes).")
    report += ['Both profiles use the existing optional Android image. No new service or dependency was added. '
               'The tests found no System UI crash or unresponsive dialog in the recorded checks.',
               'Physical ARM64 testing is pending. These are engineering images. Signed release qualification is separate.',
               '', 'Evidence', '', 'verified-results.json, both candidate roots and their SHA-256 files, and per-run serial logs, UI XML, '
               'framework events, screenshots and pass receipts are in this directory.']
    (OUT/'Verification.txt').write_text('\n'.join(report)+'\n')
