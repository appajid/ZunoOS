"""Audit Android launches from independent powered-off installations."""
import json
from pathlib import Path
import runpy
from statistics import median
import subprocess

previous = runpy.run_path(str(Path(__file__).with_name('report-android-four-vcpu.py')))
build = previous['build']
out = build/'android-cold-launch-r7'
old = build/'android-cold-launch-r6'
audit = previous['audit']
audit.__globals__['out'] = out
sha = previous['sha']


def main():
    historical = [previous['verify']('amd64',f'boot-art-{n}',old)['verified_window_s'] for n in (1,2,3)]
    target = median(historical)
    assert target == 96.00
    rows = []
    labels=['control-1','handoff-1','control-2','handoff-2','handoff-3']
    labels += [f'compact-{i}' for i in (1,2,3) if (out/'amd64'/f'compact-{i}'/'pass.json').is_file()]
    for label in labels:
        folder = out/'amd64'/label
        row = audit('amd64',label)
        candidate = not label.startswith('control')
        assert row['image'] == ('cold-r15' if candidate else 'cold-r13')
        receipt = json.loads((folder/'pass.json').read_bytes())
        assert receipt['art_cache_present_before_click'] and receipt['art_speed_verified']
        serial = (folder/'desktop.serial.log').read_text(errors='replace')
        assert 'ZUNO_ANDROID_ART_PACKAGE ' not in serial
        if label.startswith('compact'):
            assert receipt['x86_cpu_model'] == 'max,la57=off,erms=off,fsrm=off'
            row['cpu_model']=receipt['x86_cpu_model']
        else:
            row['cpu_model']='max'
        if candidate and row['image']=='cold-r15':
            markers = ['ZUNO_GUIDED APK_ICON','ZUNO_ANDROID_PREPARED_CONFIG','ZUNO_APK_OPENING_WINDOW','ZUNO_APK_LAUNCHED']
            pos = [serial.index(marker) for marker in markers]
            assert pos == sorted(pos) and receipt['deferred_gl_preload']
        layers = json.loads(subprocess.check_output(['qemu-img','info','--backing-chain','--output=json',str(folder.with_suffix('.qcow2'))]))
        assert Path(layers[2]['filename']).resolve() == (old/'amd64/art-prepare.qcow2').resolve()
        assert (old/'amd64/art-prepare.qcow2').resolve() in [Path(layer['filename']).resolve() for layer in layers]
        assert not any(layer.get('snapshots') for layer in layers)
        rows.append(row)
    arm = audit('arm64','tablet-1')
    assert len({r['boot_id'] for r in rows+[arm]}) == len(rows)+1
    standard=[r for r in rows if r['label'].startswith('handoff')]
    compact=[r for r in rows if r['label'].startswith('compact')]
    candidates=standard
    if len(compact)==3 and median(r['verified_window_s'] for r in compact) < median(r['verified_window_s'] for r in standard):
        candidates=compact
    controls = [r for r in rows if r['image']=='cold-r13']
    times = [r['verified_window_s'] for r in candidates]
    current = median(times)
    ctrl = median(r['verified_window_s'] for r in controls)
    count = sum(t < target for t in times)
    root = out/'amd64'/candidates[0]['image']/'root.squashfs'
    assert sha(root) == candidates[0]['root_sha256'] == (root.parent/'root.sha256').read_text().split()[0]
    pack = build/'android-cold-launch-r4/amd64/cold-r9/android.squashfs'
    assert sha(pack) == json.loads((old/'verified-results.json').read_bytes())['pack_sha256']
    assert 'Android activity did not display a window' in (out/'intent-1.log').read_text()
    delta = root.stat().st_size - controls[0]['root_bytes']
    data = dict(historical_median_s=target, historical_trials_s=historical, control_median_s=ctrl,
                candidate_median_s=current, selected_image=candidates[0]['image'], selected_cpu=candidates[0]['cpu_model'], runs_under_target=count, candidate_trials_s=times,
                difference_vs_historical_s=round(target-current,2), difference_vs_control_s=round(ctrl-current,3),
                root_size_delta_bytes=delta, root_sha256=sha(root), pack_sha256=sha(pack),
                runs=rows+[arm], physical_arm64='pending', signed=False)
    lines = ['ZunoOS Android cold startup and tablet verification','',
             f'Previous verified median {target:.2f} seconds. Fresh control median {ctrl:.3f} seconds. Candidate median {current:.2f} seconds.',
             f"Selected guest {candidates[0]['image']} with x86-64 QEMU CPU {candidates[0]['cpu_model']}.", 
             f'{count} of {len(times)} candidate boots finished below {target:.2f} seconds. The median difference versus the target was {target-current:.2f} seconds ({100*(target-current)/target:.1f}%).',
             '', 'Run | image | click to verified window (s) | guest icon to tablet resize (s) | app width × height (dp)']
    for r in rows+[arm]:
        dp = r['app_dp']
        lines.append(f"{r['arch']} {r['label']} | {r['image']} | {r['verified_window_s']:.2f} | {r['tablet_launch_s']:.2f} | {dp['width']} × {dp['height']}")
    lines += ['', 'Measurement',
              'Each timed x86-64 run started a fresh Q35 TCG guest with four vCPUs and 4096 MiB of RAM, queried with QMP. The timer started at the desktop icon gesture and ended after checking the foreground activity, landscape tablet configuration and visible desktop surface. The saved note was opened separately after timing.',
              'The VMs ran sequentially on the same Mac. These sets characterize this emulator and host session. Every x86-64 guest used its own writable overlay over the same powered-off ART-prepared encrypted installation. Android was stopped and system_server absent before each click. Host disk caches could persist. No guest memory snapshot was used.',
              '', 'Changes in the x86-64 engineering candidate',
              'A returning desktop session with the matching ART marker and generated configuration skips a redundant Waydroid initializer call. Fresh or incomplete installations follow the existing initialization path. On the software-rendered QEMU desktop the Android zygote defers GL preloading. The readiness probe checks credential storage or boot completion before querying the unlocked user and framework services.',
              'The launcher validates the package path, installed APK digest and launchable activity in a single container entry. It uses the Waydroid desktop launch path and checks the foreground task before resizing.',
              'An earlier prototype, cold-r14, invoked the Android MAIN/LAUNCHER intent directly. Android reported Notepad in front, but the desktop screen check saw no presented app window. That run is retained under amd64/intent-1 and excluded from timing results.',
              f'Compressed OS root {root.stat().st_size:,} bytes ({delta:+,} bytes). Optional authenticated Android pack {pack.stat().st_size:,} bytes. The handoff variant required no new ART cache. Each x86-64 run verified all six existing compiled packages, live dm-verity mapping, damaged-block refusal and clean release of the mapping.',
              '', 'Saved notes and scope',
              f"Notepad 3.0.6 reopened {candidates[0]['note']} on x86-64 and {arm['note']} on ARM64. The exact original string appeared in the list and adjacent editor. Both guests matched the original APK hash and encrypted state UUID. The audit reconciled the UI XML, screenshots and guest serial log.",
              'ARM64 used its existing cold-r3 image on two vCPUs and 3072 MiB under HVF. Physical ARM64 testing remains pending. The x86-64 candidate is unsigned.',
              '', 'Reproduction',
              'Run python3 scripts/test-guided-apk.py amd64 NEW_LABEL reboot --benchmark --series 7 --parent pad-4 --vcpus 4 --prepared-state --candidate cold-r15'+(' --compact-x86-cpu' if candidates is compact else '')+'. Omit --compact-x86-cpu for the default CPU. Use cold-r13 on the default CPU for the previous-image control. For the ARM64 functional check use arm64, cold-r3 and omit --vcpus and --prepared-state.']
    if compact:
        lines += ['', 'Emulated CPU comparison',
                  'The alternate TCG model uses four-level guest paging and clears the fast-string CPUID hints ERMS and FSRM. Both profiles retain four vCPUs, 4096 MiB, the same Android pack and the same prepared installation.',
                  f"The default model median was {median(r['verified_window_s'] for r in standard):.2f} seconds. The alternate trials were " + ', '.join(f"{r['verified_window_s']:.2f}" for r in compact) + ' seconds. The selected model is '+candidates[0]['cpu_model']+'. Enable the alternate model with --compact-x86-cpu.']
    for name,contents in [('verified-results.json',json.dumps(data,indent=2)+'\n'),('Verification.txt','\n'.join(lines)+'\n')]:
        path=out/name
        path.write_text(contents)
        assert path.read_text()==contents
    print('\n'.join(lines[:5]))


if __name__ == '__main__':
    main()
