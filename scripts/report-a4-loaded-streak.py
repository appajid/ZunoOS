"""Verify every attempt in the signed 1.3.10 loaded cold-launch repeat."""
import json
from pathlib import Path
import runpy
from statistics import median

from notepad_load_gate import delivered_load, worker_cores

checks = runpy.run_path(str(Path(__file__).with_name('report-a4-cold-isolation.py')))
read, sha, build = checks['read'], checks['sha'], checks['build']


def main():
    out = build / 'a4-notepad-cold-r10'
    prior = build / 'a4-notepad-cold-r8'
    reference = read(prior / 'verified-results.json')
    old_protocol = reference['series']['protocol']
    protocol_file = out / 'loaded-series.json'
    plan = read(protocol_file)
    attempts = plan['attempts']
    assert plan['reference'] == prior.name and plan['trials'] == list(range(1, 9))
    assert plan['stop_after_consecutive'] == 4 and plan['attempts_limit'] == 8
    assert 4 <= len(attempts) <= 8
    assert plan['workers_exit_codes'] == [0, 0, 0] and len(set(plan['pids'])) == 3
    for setting in ('profile', 'workload', 'workers', 'warmup_s', 'logical_cpus', 'strict_limit_s',
                    'minimum_interval_cpu_cores', 'interval_evaluation_min_s'):
        assert plan[setting] == old_protocol[setting], setting
    rows = checks['audit_receipts'](out)
    profile = plan['profile']
    prior_key = f'amd64/{profile}/boot-1'
    prior_receipt = prior / prior_key / 'receipt.json'
    assert sha(prior_receipt) == reference['runs'][prior_key]['receipt_sha256']
    base = read(prior_receipt)
    arm = rows['arm64/standard/boot-1']
    assert arm['note'] == reference['runs']['arm64/standard/boot-1']['note']
    sequence = []
    streak = best = 0
    previous = plan['declared_utc']
    for i, attempt in enumerate(attempts, 1):
        assert attempt['trial'] == i and previous <= attempt['started_utc'] < attempt['finished_utc']
        previous = attempt['finished_utc']
        key = f'amd64/{profile}/boot-{i}'
        entry = dict(trial=i, passed=False)
        if 'seconds' in attempt:
            row = rows[key]
            assert attempt['seconds'] == row['seconds']
            assert row['note'] == reference['runs'][prior_key]['note']
            current = read(out / key / 'receipt.json')
            for field in ('parent', 'root_sha256', 'cms_sha256', 'runtime_pack', 'cpu_model', 'guest_cpu_flags',
                          'host_tcg_cache_mib_requested', 'qmp_guest_resources', 'android_service_properties',
                          'window_settings_after', 'guest_clocksource'):
                assert current[field] == base[field], field
            for field in ('rescued_input_sha256','qemu_version'):
                assert current['runtime'][field] == base['runtime'][field], field
            samples_path = out / key / 'host-samples.json'
            samples = read(samples_path)
            assert samples[0]['elapsed_s'] == 0 and samples[-1]['elapsed_s'] == row['seconds']
            load = delivered_load(plan, attempt, samples)
            assert load['minimum'] == attempt['minimum_delivered_cores']
            entry.update(seconds=row['seconds'], load=load, samples_sha256=sha(samples_path),
                         passed=row['seconds'] < plan['strict_limit_s'] and load['verified'])
        else:
            assert key not in rows
            entry['error'] = attempt['error']
        streak = streak + 1 if entry['passed'] else 0
        best = max(streak, best)
        if streak == 4:
            assert i == len(attempts)
        sequence.append(entry)
    assert previous <= plan['load_stopped_utc']
    assert best == 4 or len(attempts) == 8
    assert len(rows) == 1 + sum('seconds' in a for a in sequence)
    warmup = worker_cores(plan['before_warmup'], plan['after_warmup'])
    status = 'PASS' if best == 4 else 'DID NOT PASS'
    window = list(range(len(attempts)-3, len(attempts)+1)) if best == 4 else []
    result = dict(version='1.3.10', slot='B', profile=profile, status=status, qualifying_trials=window,
                  longest_qualifying_streak=best, attempts=sequence, measured_warmup_cores=warmup,
                  prior_loaded_times=reference['series']['seconds'], prior_verified_sha256=sha(prior/'verified-results.json'),
                  protocol_sha256=sha(protocol_file), runs=rows, physical_ARM64='pending')
    lines = ['ZunoOS 1.3.10 signed slot B | Android Notepad cold-launch repeat', '',
             f'{status}. Longest qualifying streak: {best}. Qualifying four-boot window: {window}.',
             'Up to eight consecutive fresh x86-64 QEMU guests, stopping at the first four consecutive verified launches strictly below 82.68 s. A failed attempt resets the streak. All attempts are included.',
             'Four virtual CPUs, 4096 MiB RAM, Q35 TCG. The Android runtime and Notepad were stopped before the desktop icon click. Time ends at the first captured frame showing the original note. Host file caches may persist.',
             f'Three default-priority SHA-256 workers ran from warm-up through the last x86 boot. Warm-up averaged {warmup:.3f} cores. Each passing boot requires at least 2.4 worker cores during warm-up, over the whole boot and launch, and in each measured launch interval of at least one second.',
             'The per-boot receipt and comparison cover the original powered-off disk, signed root, runtime pack, desktop settings, CPU model, memory, QEMU version and translation-cache size.', '',
             'Attempt | Click to visible note (s) | Mean worker cores during launch | Lowest sample interval | Qualified']
    for a in sequence:
        if 'seconds' in a:
            lines.append(f"{a['trial']} | {a['seconds']:.3f} | {a['load']['launch']:.3f} | {a['load']['lowest_interval']:.3f} | {a['passed']}")
        else:
            lines.append(f"{a['trial']} | {a['error']} | n/a | n/a | False")
    times = [a['seconds'] for a in sequence if 'seconds' in a]
    if times:
        lines += ['', f'Median of all {len(times)} completed x86 launches: {median(times):.3f} s.']
    def app_services_median(runs):
        return median(r['guest_stages_s']['container_to_app_services'] for r in runs.values()
                      if r['architecture'] == 'amd64')
    if times:
        new, old = app_services_median(rows), app_services_median(reference['runs'])
        result['container_to_app_services_median_guest_seconds'] = dict(current=new, prior=old)
        lines.append(f'Median from Android container start to app services ready: {new:.3f} guest seconds in this test, {old:.3f} in the prior loaded series. These phase markers use the guest clock.')
    lines += [f"Earlier loaded group on this configuration: {reference['series']['seconds']} seconds.",
              '', 'Saved-note verification',
              'Verified x86-64 note: '+', '.join(sorted({r['note'] for r in rows.values() if r['architecture']=='amd64'})),
              f"ARM64 QEMU HVF, 2 vCPUs and 3072 MiB: {arm['note']} reopened in {arm['seconds']:.3f} s.",
              'The release audit verified the enrolled update signer, CMS and root hash, the installed APK digest, screenshot text, the saved text in both tablet panes and window controls. Physical ARM64 testing remains pending.']
    for name, content in [('results.txt', '\n'.join(lines)+'\n'),
                          ('verified-results.json', json.dumps(result, indent=2)+'\n')]:
        (out / name).write_text(content)
        assert (out / name).read_text() == content
    print('\n'.join(lines))


if __name__ == '__main__':
    main()
