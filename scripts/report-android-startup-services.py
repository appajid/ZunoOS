"""Audit the four-vCPU launch experiment from the original Notepad installation."""
import json
from pathlib import Path
import re
import runpy
from statistics import median
import subprocess

tools = runpy.run_path(str(Path(__file__).with_name('report-android-four-vcpu.py')))
build = tools['build']
out = build / 'android-cold-launch-r8'
audit = tools['audit']
audit.__globals__['out'] = out
sha = tools['sha']


def checked_run(label, candidate, prepared, tcg_cache_mib=None, expected_cpu='max,la57=off,erms=off,fsrm=off'):
    row = audit('amd64', label, tcg_cache_mib)
    folder = out / 'amd64' / label
    receipt = json.loads((folder / 'pass.json').read_bytes())
    assert row['image'] == candidate and receipt['art_speed_verified']
    assert receipt['x86_cpu_model'] == expected_cpu
    assert receipt['art_cache_present_before_click'] == prepared
    if tcg_cache_mib:
        def jit(name):
            return (folder / f'tcg-{name}.txt').read_text()
        at_window = jit('at-window')
        capacity = int(re.search(r'gen code size\s+\d+/(\d+)', at_window)[1])
        assert (tcg_cache_mib-2)*1024**2 <= capacity <= tcg_cache_mib*1024**2
        def flushes(trace):
            return int(re.search(r'TB flush count\s+(\d+)', trace)[1])
        row['tcg_capacity_bytes'] = capacity
        row['tcg_flushes_during_launch'] = flushes(at_window) - flushes(jit('before-icon'))
    if candidate == 'cold-r16':
        assert receipt['deferred_gl_preload']
    if prepared:
        serial = (folder / 'desktop.serial.log').read_text(errors='replace')
        assert 'ZUNO_ANDROID_ART_PACKAGE ' not in serial
    chain = json.loads(subprocess.check_output([
        'qemu-img', 'info', '--backing-chain', '--output=json', str(folder.with_suffix('.qcow2'))]))
    paths = [Path(item['filename']).resolve() for item in chain]
    parent = out if candidate == 'cold-r16' and prepared else build / 'android-cold-launch-r6'
    assert paths[2] == (parent / 'amd64/art-prepare.qcow2').resolve()
    assert (build / 'guided-apk-r1/amd64/pad-4.qcow2').resolve() in paths
    assert all(not item.get('snapshots') for item in chain[:3])
    return row


def main():
    prior = build / 'android-cold-launch-r7'
    baseline = [tools['verify']('amd64', f'compact-{i}', prior)['verified_window_s'] for i in (1, 2, 3)]
    target = median(baseline)
    assert target == 92.43
    controls = [checked_run(f'control-{i}', 'cold-r15', True) for i in (1, 2)]
    prep = checked_run('art-prepare', 'cold-r16', False)
    trials = [checked_run(f'services-{i}', 'cold-r16', True) for i in (1, 2, 3)]
    arm = audit('arm64', 'tablet-1')
    emulator_trials = []
    if median(r['verified_window_s'] for r in trials) >= target:
        emulator_trials = [checked_run(f'translator-{i}', 'cold-r15', True, 2048) for i in (1, 2, 3)]
    parents = []
    fast = []
    if (out / 'amd64/compact-parent-1/pass.json').exists():
        parents.append(checked_run('compact-parent-1', 'cold-r13', True))
        if parents[0]['verified_window_s'] < target:
            parents.extend(checked_run(f'compact-parent-{i}', 'cold-r13', True) for i in (2, 3))
        if len(parents) != 3 or median(r['verified_window_s'] for r in parents) >= target:
            fast = [checked_run(f'fast-pack-{i}', 'cold-r17', True) for i in (1, 2, 3)]
    rows = [*controls, prep, *trials, *emulator_trials, *parents, *fast, arm]
    assert len({r['boot_id'] for r in rows}) == len(rows)
    serial = (out / 'amd64/art-prepare/desktop.serial.log').read_text(errors='replace')
    def stamp(event):
        return float(re.search(r'\[\s*([0-9.]+)\] prepare-android-art\[\d+\]: '+event, serial)[1])
    once = round(stamp('ZUNO_ANDROID_ART_READY') - stamp('ZUNO_ANDROID_ART_STORAGE before'), 2)
    samples = [int(n) for n in re.findall(r'prepare-android-art\[\d+\]: (\d+)\s+/data/(?:dalvik-cache|app)\s*$', serial, re.M)]
    assert len(samples) == 4
    kib = sum(samples[2:]) - sum(samples[:2])
    packages = (Path(__file__).resolve().parents[1] / 'config/app-profiles/android-art-startup-services').read_text().splitlines()
    initial_status = {}
    original_dex = (out / 'amd64/control-2/art-services.txt').read_text()
    for pkg in packages:
        assert 'ZUNO_ANDROID_ART_PACKAGE '+pkg in serial
        pattern = r'\['+re.escape(pkg)+r'\]\s+path:[^\n]+\s+x86_64: \[status=([^\]]+)\]'
        initial_status[pkg] = re.search(pattern, original_dex)[1]
    assert initial_status == {p: 'speed' if p == 'com.android.keychain' else 'verify' for p in packages}
    pack = build / 'android-cold-launch-r4/amd64/cold-r9/android.squashfs'
    digest = sha(pack)
    assert digest == json.loads((prior / 'verified-results.json').read_bytes())['pack_sha256']
    root = out / 'amd64/cold-r16/root.squashfs'
    assert sha(root) == trials[0]['root_sha256'] == (root.parent / 'root.sha256').read_text().split()[0]
    delta = root.stat().st_size - controls[0]['root_bytes']
    groups = [g for g in (trials, emulator_trials, parents, fast) if len(g) == 3]
    selected = min(groups, key=lambda g: median(r['verified_window_s'] for r in g))
    selected_pack = pack
    if fast:
        fast_dir = out / 'amd64/cold-r17'
        hashes = dict(line.split()[::-1] for line in (fast_dir/'artifacts.sha256').read_text().splitlines())
        assert sha(fast_dir/'root.squashfs') == hashes['root.squashfs'] == fast[0]['root_sha256']
        assert sha(fast_dir/'android.squashfs') == hashes['android.squashfs']
        metadata = (fast_dir/'verity-format.txt').read_text()
        sectors = 8 * int(re.search(r'^Data blocks:\s+(\d+)$', metadata, re.M)[1])
        verified_hash = re.search(r'^Root hash:\s+([a-f0-9]{64})$', metadata, re.M)[1]
        for row in fast:
            status = (out / 'amd64' / row['label'] / 'verity-state.txt').read_text()
            assert f'0 {sectors} verity V' in status
        assert verified_hash in (out/'amd64/fast-pack-3/active-verity-table.txt').read_text()
        assert 'ZUNO_QEMU_VERIFIED_MEDIA_BUILT' in (out/'fast-pack-build.serial.log').read_text()
        if selected is fast:
            selected_pack = fast_dir/'android.squashfs'
    values = [r['verified_window_s'] for r in selected]
    current = median(values)
    control = median(r['verified_window_s'] for r in controls)
    count = sum(v < target for v in values)
    result = dict(historical_seconds=baseline, historical_median_seconds=target, fresh_control_median_seconds=control,
                  selected_image=selected[0]['image'], selected_tcg_mib=2048 if selected is emulator_trials else 'default',
                  service_policy_launch_seconds=[r['verified_window_s'] for r in trials],
                  selected_root_sha256=selected[0]['root_sha256'], candidate_seconds=values, candidate_median_seconds=current, trials_under_target=count,
                  difference_vs_historical_seconds=round(target-current,2), difference_vs_fresh_control_seconds=round(control-current,3),
                  reduction_vs_historical_percent=round(100*(target-current)/target,2),
                  selected_pack_bytes=selected_pack.stat().st_size, extra_art_packages=packages, original_compiler_states=initial_status, preparation_seconds=once, additional_art_kib=kib,
                  root_size_delta_bytes=selected[0]['root_bytes']-controls[0]['root_bytes'],
                  art_policy_root_sha256=sha(root), original_pack_sha256=digest,
                  root_sha256=selected[0]['root_sha256'], pack_sha256=sha(selected_pack),
                  pack_path=str(selected_pack.relative_to(build)), pack_delta_bytes=selected_pack.stat().st_size-pack.stat().st_size,
                  runs=rows, physical_arm64='pending', signed=False)
    lines = [
        'ZunoOS Android cold launch and Notepad persistence in QEMU', '',
        f'Historical median {target:.2f} s. Fresh control median {control:.3f} s. Candidate median {current:.2f} s.',
        f'{count} of {len(values)} candidate boots were below {target:.2f} s. Improvement from the historical median {target-current:.2f} s ({100*(target-current)/target:.1f}%).',
        '', 'Guest  |  Run  |  Image  |  Click to verified window (s)  |  App window (dp)']
    for row in rows:
        size = row['app_dp']
        lines.append(f"{row['arch']}  |  {row['label']}  |  {row['image']}  |  {row['verified_window_s']:.2f}  |  {size['width']} × {size['height']}")
    lines += ['', 'Method',
              'Four x86-64 Q35 TCG vCPUs, 4096 MiB guest RAM, four-level guest paging, with ERMS and FSRM disabled as in the baseline. QMP verified CPU count, memory size and read-only raw Android media. The image-policy trials used the default TCG cache.',
              'Each run cold-booted an independent disk overlay with Android stopped. The timer starts at the desktop launcher click and ends when the correct foreground app, tablet geometry and visible desktop window have been checked. It excludes the subsequent note-open check. Host filesystem caches could persist. The preparation run is excluded from the launch median.',
              '', 'Footprint and preparation',
              'The experimental cold-r16 image requests Android speed compilation of these four additional apps during one-time maintenance after launch. The policy includes '+', '.join(packages)+'.',
              f'One-time preparation took {once:.2f} s. The measured /data/app and /data/dalvik-cache change was {kib/1024:+.2f} MiB. OS root {root.stat().st_size:,} bytes ({delta:+,} bytes). Optional authenticated Android pack {pack.stat().st_size:,} bytes.',
              'Each measured cold-r16 boot checked the completion marker, all ten package compiler states, the APK digest, a healthy dm-verity mapping, refusal of a damaged test block and clean runtime teardown.',
              '', 'Tablet and original note',
              f"x86-64 reopened {trials[0]['note']}. ARM64 reopened {arm['note']}. The audit matched the original encrypted state UUID, APK and text in both the list and adjacent editor, and verified screenshots and serial logs against their recorded digests.",
              'ARM64 used the existing cold-r3 guest, two vCPUs and 3072 MiB under HVF. Physical ARM64 remains pending. This x86-64 engineering candidate is unsigned.',
              '', 'Reproduce',
              'python3 scripts/test-guided-apk.py amd64 NEW_LABEL reboot --benchmark --series 8 --parent pad-4 --candidate cold-r16 --compact-x86-cpu --vcpus 4 --prepared-state',
              'python3 scripts/test-guided-apk.py arm64 NEW_LABEL reboot --benchmark --series 8 --parent pad-4 --candidate cold-r3']
    lines += ['', 'Original compiler state', 'The control reported verify for Network Stack, ExtServices and MediaProvider. KeyChain already reported speed from the system image.']
    lines += ['', f'Extended ART policy median {median(r["verified_window_s"] for r in trials):.2f} s across three prepared boots, against the {control:.2f} s fresh control median.']
    if emulator_trials:
        rss = [round(r['host_qemu_rss_at_window_kib']/1024) for r in emulator_trials]
        lines += ['', 'Emulator translation cache',
                  'The same six-package cold-r15 control image was tested with a 2048 MiB host translation cache. Four guest vCPUs and 4096 MiB guest RAM were maintained. The emulator can reserve about 1024 MiB more translation capacity on the Mac.',
                  f'Host QEMU process RSS at the verified window was {rss} MiB across the three boots.',
                  
                  'To reproduce the 2048 MiB profile use --candidate cold-r15 --tcg-cache-mib 2048 with the other x86-64 benchmark flags above.']
    if parents:
        lines += ['', 'Parent image comparison', 'The cold-r13 image was run with the same four-vCPU compact model, prepared installation and default translation cache. A first boot below the target qualified the configuration for two further measurements. Only groups of three are eligible for selection.']
    if fast:
        fast_path = out / 'amd64/cold-r17/android.squashfs'
        lines += ['', 'Authenticated LZ4 media',
                  'The root inherits the cold-r15 launcher. The precompiled Android application data is shared with the controls. The Android media is rebuilt from the authenticated cold-r9 pack with the android-fast-pack builder phase.',
                  f'The optional Android pack uses LZ4-HC and 64 KiB SquashFS blocks. It is {fast_path.stat().st_size:,} bytes ({(fast_path.stat().st_size-pack.stat().st_size)/1024**2:+.2f} MiB, {100*(fast_path.stat().st_size/pack.stat().st_size-1):.1f}% more than the original). Guest RAM, host translation-cache allocation and ART data are the same as in the controls.',
                  'The builder compared decoded pack contents, symlinks and file metadata with the original, generated a fresh verity tree and verified it before writing its root hash into the guest root. The original files, six-package ART data and tablet launcher were reused.']
    lines += ['', 'Selected profile',
              f'{selected[0]["image"]}, host translation cache {result["selected_tcg_mib"]}, median {current:.2f} s. Selected compressed root {selected[0]["root_bytes"]:,} bytes. Optional media {selected_pack.stat().st_size:,} bytes.',
              'Reproduce using --candidate '+selected[0]['image']+' --prepared-state --compact-x86-cpu --vcpus 4 --benchmark --series 8 --parent pad-4'+(' --tcg-cache-mib 2048' if selected is emulator_trials else '')+'.']
    for name, content in [('verified-results.json', json.dumps(result, indent=2)), ('Verification.txt', '\n'.join(lines))]:
        path = out / name
        path.write_text(content+'\n')
        assert path.read_text() == content+'\n'
    print('\n'.join(lines[:4]))


if __name__ == '__main__':
    main()
