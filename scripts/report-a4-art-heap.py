"""Compare the signed desktop's 16 and 32 MiB ART initial heap under host load."""
import json
import re
import runpy
from pathlib import Path
from statistics import median

from notepad_load_gate import delivered_load

audit = runpy.run_path(str(Path(__file__).with_name('report-a4-cold-isolation.py')))
build, sha, read = audit['build'], audit['sha'], audit['read']
control = 'lz4-compact-cache-desktop-io'
candidate = 'lz4-compact-cache-desktop-heap32-io'
markers = {
    'start': 'boot_progress_start', 'preload_started': 'boot_progress_preload_start',
    'preload_ended': 'boot_progress_preload_end', 'system_run': 'boot_progress_system_run',
    'package_ready': 'boot_progress_pms_ready', 'activity_ready': 'boot_progress_ams_ready',
    'screen_enabled': 'wm_boot_animation_done', 'user_unlocked': 'am_user_state_changed',
}


def boot_phases(folder):
    path = folder/'android-boot-events.txt'
    text = path.read_text()
    points = {}
    for key, tag in markers.items():
        value = r'\[0,3\]' if key == 'user_unlocked' else r'\d+'
        matches = re.findall(r'^\s*([\d.]+)\s+\d+\s+\d+\s+I '+tag+r':\s*'+value, text, re.M)
        assert len(matches) == 1, (path, tag, matches)
        points[key] = float(matches[0])
    assert list(points.values()) == sorted(points.values())
    keys = list(points)
    phases = {a+'__'+b: round(points[b]-points[a], 3) for a,b in zip(keys,keys[1:])}
    return dict(points=points, durations=phases, events_sha256=sha(path))


def historical(n):
    source = build/f'a4-notepad-cold-r{n}'
    proof = read(source/'verified-results.json')
    phases = {}
    for key, run in proof['runs'].items():
        if run['profile'] == control:
            folder = source/key
            assert sha(folder/'receipt.json') == run['receipt_sha256']
            assert sha(folder/'desktop.serial.log') == run['serial_sha256']
            phases[key] = boot_phases(folder)
    assert len(phases) == {8:4,10:8}[n]
    medians = {name:median(p['durations'][name] for p in phases.values())
               for name in next(iter(phases.values()))['durations']}
    return dict(source_sha256=sha(source/'verified-results.json'), medians=medians, boots=phases)


def main():
    out = build/'a4-notepad-cold-r11'
    protocol_path = out/'loaded-series.json'
    plan = read(protocol_path)
    order = [control] + [candidate]*4 + [control]
    assert plan['profiles']==order and plan['candidate_trials']==[2,3,4,5]
    assert plan['trials']==list(range(1,7)) and len(plan['attempts'])==6
    assert plan['workers_exit_codes']==[0,0,0] and len(set(plan['pids']))==3
    previous = build/'a4-notepad-cold-r10'
    prev_plan = read(previous/'loaded-series.json')
    for field in ('workers','workload','warmup_s','minimum_interval_cpu_cores','strict_limit_s','interval_evaluation_min_s','logical_cpus'):
        assert plan[field]==prev_plan[field]
    checked = audit['audit_receipts'](out)
    prev_proof = read(previous/'verified-results.json')
    reference_key = 'amd64/'+control+'/boot-1'
    reference_file = previous/reference_key/'receipt.json'
    assert sha(reference_file)==prev_proof['runs'][reference_key]['receipt_sha256']
    baseline = read(reference_file)
    attempts = []
    last = plan['declared_utc']
    for i,(attempt,profile) in enumerate(zip(plan['attempts'],order),1):
        assert attempt['trial']==i and attempt['profile']==profile
        assert last<=attempt['started_utc']<attempt['finished_utc']
        last = attempt['finished_utc']
        key = f'amd64/{profile}/boot-{i}'
        row = dict(trial=i, heap_mib=32 if profile==candidate else 16, qualified=False)
        attempts.append(row)
        if 'error' in attempt:
            assert key not in checked
            row['error'] = attempt['error']
            continue
        run=checked[key]
        folder=out/key
        receipt=read(folder/'receipt.json')
        assert run['seconds']==attempt['seconds'] and run['note']==prev_proof['runs'][reference_key]['note']
        for field in ('parent','root_sha256','cms_sha256','runtime_pack','qmp_guest_resources','cpu_model',
                      'guest_cpu_flags','host_tcg_cache_mib_requested','window_settings_after','guest_clocksource'):
            assert receipt[field]==baseline[field],field
        for field in ('rescued_input_sha256','qemu_version'):
            assert receipt['runtime'][field]==baseline['runtime'][field]
        expected=dict(baseline['android_service_properties'])
        expected['dalvik.vm.heapstartsize']=f"{row['heap_mib']}m"
        assert receipt['android_service_properties']==expected
        samples_file=folder/'host-samples.json'
        samples=read(samples_file)
        assert samples[0]['elapsed_s']==0 and samples[-1]['elapsed_s']==run['seconds']
        load=delivered_load(plan,attempt,samples)
        row.update(seconds=run['seconds'], load=load, samples_sha256=sha(samples_file),
                   qualified=load['verified'] and run['seconds']<plan['strict_limit_s'],
                   editor_memory_kib=receipt['editor_memory_kib'], phases=boot_phases(folder),
                   services_guest_seconds=run['guest_stages_s']['container_to_app_services'],
                   system_timings_sha256=sha(folder/'system-server-timings.txt'))
    assert last<=plan['load_stopped_utc']
    arm=checked['arm64/standard/boot-1']
    assert arm['note']==prev_proof['runs']['arm64/standard/boot-1']['note']
    assert len(checked)==1+sum('seconds' in r for r in attempts)
    group=attempts[1:5]
    passed=all(r['qualified'] for r in group)
    history={str(n):historical(n) for n in (8,10)}
    old,new=[h['medians'] for h in history.values()]
    phase=max(new,key=lambda k:new[k]-old[k])
    lines=['Signed ZunoOS 1.3.10 | Android Notepad cold startup and ART heap comparison','',
           'Four consecutive 32 MiB trials: '+('PASS' if passed else 'DID NOT PASS')+'.',
           'Predeclared boot order: 16 MiB control, four 32 MiB candidate boots, 16 MiB control. Three normal-priority SHA-256 workers ran across all six fresh QEMU boots. The target is strictly below 82.68 seconds on each candidate boot, meeting a 2.4-worker-core floor throughout the measured intervals.',
           'Four x86 virtual CPUs and 4096 MiB. Android and Notepad were stopped before the desktop icon click. Timing ended at the first captured frame containing the original note. Host file caches may persist. The boot order brackets time-dependent effects but does not eliminate them.',
           '', 'Trial | Initial heap (MiB) | Visible note (s) | Lowest worker cores across required checks | System server PSS (MiB) | Notepad PSS (MiB) | Used guest RAM (MiB)']
    for r in attempts:
        if 'error' in r:
            lines.append(f"{r['trial']} | {r['heap_mib']} | {r['error']}")
        else:
            m=r['editor_memory_kib']
            lines.append(f"{r['trial']} | {r['heap_mib']} | {r['seconds']:.3f} | {r['load']['minimum']:.3f} | {m['system_server_pss']/1024:.1f} | {m['notepad_pss']/1024:.1f} | {m['guest_used']/1024:.1f}")
    lines+=['','PSS apportions shared pages among processes. RAM and PSS are single snapshots with the reopened editor visible, after timing.']
    medians={}
    for heap in (16,32):
        sample=[r for r in attempts if r['heap_mib']==heap and 'seconds' in r]
        if sample:
            medians[heap]=dict(click_s=median(r['seconds'] for r in sample),
                               services_guest_s=median(r['services_guest_seconds'] for r in sample),
                               memory_kib={k:median(r['editor_memory_kib'][k] for r in sample) for k in sample[0]['editor_memory_kib']})
            lines.append(f"{heap} MiB: median click to note {medians[heap]['click_s']:.3f} s; median container start to app services ready {medians[heap]['services_guest_s']:.3f} guest seconds.")
    if not passed:
        lines+=['','Release decision: retain the 16 MiB initial heap on signed 1.3.10. The 32 MiB test setting applied only to the x86 guest test overlays and did not qualify for promotion.']
    if 16 in medians and 32 in medians:
        for size in (16,32):
            mem=medians[size]['memory_kib']
            lines.append(f"{size} MiB initial heap: median editor-visible guest RAM {mem['guest_used']/1024:.1f} MiB, system server PSS {mem['system_server_pss']/1024:.1f} MiB, Notepad PSS {mem['notepad_pss']/1024:.1f} MiB.")
    lines+=['','Historical diagnosis',
            f'Largest increase between adjacent Android log markers from r8 (4 boots) to r10 (8 boots): {phase}. Median {old[phase]:.3f} to {new[phase]:.3f} guest seconds.',
            'The small historical samples establish a timing difference. They do not identify its cause. Android event times are compared only to other Android event times. Service markers and host click timings use separate clocks.',
            '', 'Saved notes',
            'Verified x86-64 notes: '+', '.join(sorted({r['note'] for r in checked.values() if r['architecture']=='amd64'})),
            f"ARM64 QEMU, 2 vCPUs and 3072 MiB, reopened {arm['note']} in {arm['seconds']:.3f} s.",
            'The independent audit checked update CMS and signed slot B root, installed APK, exact saved text on screen and in the tablet editor, and three window controls. Physical ARM64 testing remains pending.']
    payload=dict(version='1.3.10',slot='B',passed=passed,attempts=attempts,medians=medians,historical=history,
                 protocol_sha256=sha(protocol_path),verified_runs=checked,physical_ARM64='pending')
    for name,data in [('verified-results.json',json.dumps(payload,indent=2)),('results.txt','\n'.join(lines))]:
        path=out/name
        path.write_text(data+'\n')
        assert path.read_text()==data+'\n'
    print('\n'.join(lines))

if __name__=='__main__':
    main()
