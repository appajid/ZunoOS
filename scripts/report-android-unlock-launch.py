"""Reconcile host window timings, the authenticated pack hash and the saved Android note."""
import json
from pathlib import Path
import re
import runpy
from statistics import median

prior = runpy.run_path(str(Path(__file__).with_name('report-android-startup-services.py')))
build = prior['build']
old = prior['out']
out = build / 'android-cold-launch-r9'
checked = prior['checked_run']
audit = prior['audit']
checked.__globals__['out'] = out
audit.__globals__['out'] = out
sha = prior['sha']


def x86(label, candidate, cache=None):
    row = checked(label, candidate, True, cache)
    evidence = out/'amd64'/label
    table = (evidence/'active-verity-table.txt').read_text().splitlines()
    assert table[0].split()[4:6] == [table[1], table[1]]
    pack_info = (old/'amd64/cold-r17/verity-format.txt').read_text()
    digest = re.search(r'^Root hash:\s+([0-9a-f]{64})$', pack_info, re.M)[1]
    assert table[0].split()[11] == digest
    if candidate == 'cold-r18':
        receipt = json.loads((evidence/'pass.json').read_bytes())
        assert receipt['android_inactive_before_click']
        serial = (evidence/'desktop.serial.log').read_text(errors='replace')
        signal = re.search(r': ZUNO_ANDROID_UNLOCK_VERIFIED event=([01])\s*$', serial, re.M)
        assert signal
        row['unlock_event_observed'] = signal[1] == '1'
        row['running_container_confirmed'] = ': ZUNO_ANDROID_COLD_CONTAINER_RUNNING' in serial
        assert row['running_container_confirmed'] or ': ZUNO_ANDROID_CONTAINER_THAWED' in serial
    return row


def main():
    historical = [prior['tools']['verify']('amd64', f'fast-pack-{i}', old) for i in (1, 2, 3)]
    ref = median(r['verified_window_s'] for r in historical)
    assert ref == 90.02
    controls = [x86(label, 'cold-r17') for label in ('control-1-retry','control-2')]
    failed = out/'amd64/control-1'
    failed_serial = (failed/'desktop.serial.log').read_text(errors='replace')
    assert 'Kernel panic - not syncing: Fatal exception in interrupt' in failed_serial and not (failed/'pass.json').exists()
    assert 'Detection took' in (out/'controller-exit-check.txt').read_text()
    candidates = [x86(f'event-{i}', 'cold-r18') for i in (1, 2, 3)]
    arm = audit('arm64', 'tablet-1')
    rows = [*controls, *candidates, arm]
    assert len({r['boot_id'] for r in rows + historical}) == len(rows) + len(historical)
    values = [r['verified_window_s'] for r in candidates]
    current = median(values)
    control = median(r['verified_window_s'] for r in controls)
    count = sum(v < ref for v in values)
    image = out/'amd64/cold-r18/root.squashfs'
    pack = old/'amd64/cold-r17/android.squashfs'
    previous = json.loads((old/'verified-results.json').read_bytes())
    assert sha(pack) == previous['pack_sha256']
    assert sha(image) == candidates[0]['root_sha256'] == (image.parent/'root.sha256').read_text().split()[0]
    builder = (out/'event-build.serial.log').read_text(errors='replace')
    assert 'ZUNO_COLD_IMAGE_VERIFIED amd64' in builder and 'ALPHA_BUILD_STATUS_0' in builder
    branches = (out/'launcher-branch-check.txt').read_text().splitlines()
    assert len(branches) == 7 and any('FROZEN' in case and 'thaw called True' in case for case in branches)
    delta = image.stat().st_size - controls[0]['root_bytes']
    data = dict(historical_median_seconds=ref, historical_trials_seconds=[r['verified_window_s'] for r in historical],
                fresh_control_median_seconds=control, candidate_seconds=values, candidate_median_seconds=current,
                difference_vs_reference_seconds=round(ref-current,2), difference_vs_control_seconds=round(control-current,3),
                percent_below_reference=round(100*(ref-current)/ref,2), trials_under_target=count, runs=rows, selected_image='cold-r18', root_sha256=sha(image),
                root_size_delta_bytes=delta, pack_sha256=sha(pack), pack_bytes=pack.stat().st_size,
                excluded_control='control-1: guest kernel panic before window', physical_arm64='pending', signed=False)
    lines = ['ZunoOS Android cold startup and saved-note verification', '',
             f'x86-64 candidate median {current:.2f} seconds. Previous median {ref:.2f} seconds. Fresh control median {control:.3f} seconds.',
             f'{count} of three candidate boots finished below {ref:.2f} seconds. The median fell by {ref-current:.2f} seconds ({100*(ref-current)/ref:.1f}%) versus the archived baseline and by {control-current:.2f} seconds versus the fresh controls.',
             'The first control boot panicked in the guest kernel scheduler before displaying Notepad. Its serial log is preserved under amd64/control-1. The successful retry and second control supply the fresh control median. A controller regression check verified that a guest exit now interrupts a pending serial command.',
             '', 'Guest | Trial | OS root | Click to verified window (s) | Tablet width × height (dp)']
    for r in rows:
        geom = r['app_dp']
        lines.append(f"{r['arch']} | {r['label']} | {r['image']} | {r['verified_window_s']:.2f} | {geom['width']} × {geom['height']}")
    lines += ['', 'What changed',
              'During a returning app launch, Android waits for a user-unlock log event between direct queries to the activity manager. It checks that user 0 is unlocked and the package, window and Waydroid platform services are available. A bounded wait lets the direct query recover if the event was missed.',
              'The Linux launcher monitors the service PID while waiting. On a newly started service, it checks the live container state and can skip a redundant thaw. Other launches retain the thaw request.',
              f'The candidate observed the unlock event in {sum(r["unlock_event_observed"] for r in candidates)} of three boots and confirmed a newly running container in {sum(r["running_container_confirmed"] for r in candidates)} of three.',
              '', 'Measurement and footprint',
              'Each timed run started a fresh VM with Android stopped. The host clock started at the ZunoOS icon click and stopped after the foreground activity, landscape dimensions and visible Wayland window were verified. The note was opened after the timer stopped.',
              'The x86-64 guests ran sequentially on Q35 TCG with four vCPUs, 4096 MiB RAM, the compact CPU model and default translation cache. The OS roots used the same read-only LZ4 Android pack and independent overlays on the original powered-off, ART-prepared installation. Host file caches could persist.',
              f'The compressed OS root is {image.stat().st_size:,} bytes ({delta:+,} versus the control). The optional Android pack is {pack.stat().st_size:,} bytes, with the same digest as the previous candidate. No additional ART data or resident service was required.',
              'Six host shell cases also exercised the launcher decision for running, frozen and reused sessions, missing readiness and other operations. The cold QEMU runs checked the live container state.',
              'Checks included the pinned APK digest, six ART compiler states, the attached Android media device and verity root hash, refusal of a damaged test block and clean teardown.',
              '', 'Note persistence and scope',
              f"Notepad 3.0.6 reopened {candidates[0]['note']} on x86-64 and {arm['note']} on ARM64. Both original strings appeared in the list and adjacent editor. The audit verified the encrypted state UUID, UI XML, screenshot hashes and serial-log hashes.",
              'ARM64 used the existing cold-r3 image with two vCPUs and 3072 MiB under QEMU HVF. Physical ARM64 testing is pending. The new x86-64 root is an unsigned engineering candidate.',
              '', 'Reproduce from the source checkout',
              'python3 scripts/test-guided-apk.py amd64 NEW_LABEL reboot --benchmark --series 9 --parent pad-4 --candidate cold-r18 --vcpus 4 --compact-x86-cpu --prepared-state',
              'python3 scripts/test-guided-apk.py arm64 NEW_LABEL reboot --benchmark --series 9 --parent pad-4 --candidate cold-r3']
    for filename, content in [('Verification.txt', '\n'.join(lines)), ('verified-results.json', json.dumps(data, indent=2))]:
        path = out/filename
        path.write_text(content+'\n')
        assert path.read_text() == content+'\n'
    print('\n'.join(lines[:4]))


if __name__ == '__main__':
    main()
