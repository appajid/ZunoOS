"""Audit every declared launch and account for delivered background CPU time."""
import json
from pathlib import Path
import runpy
from statistics import median

checks=runpy.run_path(str(Path(__file__).with_name('report-a4-cold-isolation.py')))
read,sha,build=checks['read'],checks['sha'],checks['build']

def cores(first,last):
    duration=last['load_monotonic_s']-first['load_monotonic_s']
    assert duration>0 and len(first['worker_cpu_s'])==len(last['worker_cpu_s'])==3
    deltas=[b-a for a,b in zip(first['worker_cpu_s'],last['worker_cpu_s'])]
    assert all(d>=0 for d in deltas)
    return sum(deltas)/duration

def main(run_series=8,ssd=False,madvise=False,qos=False):
    if madvise and qos:
        raise ValueError('Select one SSD experiment')
    tag='qos' if qos else 'madvise' if madvise else 'ssd'
    ssd=ssd or madvise or qos
    out=build/f'a4-notepad-cold-r{run_series}'
    path=out/(f'loaded-series-{tag}.json' if ssd else 'loaded-series.json')
    protocol=read(path)
    assert protocol['trials']==[1,2,3,4] and len(protocol['attempts'])==4
    assert len(set(protocol['pids']))==3 and protocol['workers_exit_codes']==[0,0,0]
    rows=checks['audit_receipts'](out)
    series=checks['summarize'](protocol,rows)
    quiet_folder=build/'a4-notepad-cold-r7'
    quiet_evidence=read(quiet_folder/'verified-results.json')
    quiet=quiet_evidence['series'][0]
    assert quiet['all_four_verified']
    control_profile=quiet['protocol']['profile']
    expected='lz4-compact-cache-desktop-prepared-io' if run_series==9 else control_profile
    if ssd:
        assert run_series==9
        expected=f'lz4-compact-cache-desktop-ssd-{tag}-io' if madvise or qos else 'lz4-compact-cache-desktop-prepared-ssd-io'
    assert expected==protocol['profile']
    if run_series==9:
        prior=read(build/'a4-notepad-cold-r8/verified-results.json')
        assert all(prior['series']['protocol'][field]==protocol[field] for field in
                   ('workload','workers','warmup_s','strict_limit_s','minimum_interval_cpu_cores','interval_evaluation_min_s'))

    floor=protocol['minimum_interval_cpu_cores']
    warmup=cores(protocol['before_warmup'],protocol['after_warmup'])
    arm=rows['arm64/standard/boot-1']
    times=series['seconds']
    lines=['ZunoOS signed 1.3.10 | Android Notepad under sustained host CPU load','',
           'Four consecutive powered-off x86-64 QEMU boots used four vCPUs, 4096 MiB RAM and the same desktop and Android runtime settings as the quiet series. Android and the app were stopped at the icon click. The timer ends at the first screenshot displaying the original note. Host file caches can persist between boots.','',
           f"Three background SHA-256 workers ran across all four boots on a {protocol['logical_cpus']}-logical-CPU Mac. They received {warmup:.2f} CPU cores during the 30-second warm-up. The predeclared load floor was {floor:.1f} cores across the workers. Samples were taken approximately every five seconds within each timed launch.",'']
    boot_load=[]
    for a in protocol['attempts']:
        item={'trial':a['trial'],'boot_average_cores':cores(a['load_before_boot'],a['load_after_boot'])}
        boot_load.append(item)
        if 'seconds' not in a:
            item.update(load_verified=False,error=a['error'])
            lines.append(f"Launch {a['trial']} failed: {a['error']}")
            continue
        key=f"amd64/{protocol['profile']}/boot-{a['trial']}"
        row=rows[key]
        quiet_key=f"amd64/{control_profile}/boot-{quiet['protocol']['trials'][0]}"
        quiet_receipt=quiet_folder/quiet_key/'receipt.json'
        assert sha(quiet_receipt)==quiet_evidence['verified_runs'][quiet_key]['receipt_sha256']
        old,new=read(quiet_receipt),read(out/key/'receipt.json')
        for setting in ('root_sha256','cms_sha256','runtime_pack','cpu_model','qmp_guest_resources',
                        'guest_cpu_flags','host_tcg_cache_mib_requested','window_settings_after','android_service_properties'):
            assert old[setting]==new[setting],setting
        if run_series==8 or madvise or qos:
            assert old['parent']==new['parent']
        if run_series==9:
            before,after=new['before_click'],new['after_visible']
            disks={}
            for disk,stats in after['guest_disks'].items():
                old_stats=before['guest_disks'][disk]
                disks[disk]=dict(read_mib=round((stats['rd_bytes']-old_stats['rd_bytes'])/2**20,2),
                                 cumulative_read_seconds=round((stats['rd_total_time_ns']-old_stats['rd_total_time_ns'])/1e9,3))
            item.update(guest_disks=disks,host_load_1m=[before['host_load'][0],after['host_load'][0]],
                        host_swapins_pages=after['host_vm_pages']['Swapins']-before['host_vm_pages']['Swapins'])
        sample_file=out/key/'host-samples.json'
        samples=read(sample_file)
        assert samples[0]['elapsed_s']==0 and samples[-1]['elapsed_s']==row['seconds']
        intervals=[cores(s,t) for s,t in zip(samples,samples[1:])
                   if t['load_monotonic_s']-s['load_monotonic_s']>=protocol['interval_evaluation_min_s']]
        assert intervals
        mean=cores(samples[0],samples[-1])
        shortest=min(intervals)
        item.update(average_cores=mean,min_interval_cores=shortest,
                    load_verified=min(warmup,item['boot_average_cores'],mean,shortest)>=floor,
                    host_samples_sha256=sha(sample_file))
        lines.append(f"Launch {a['trial']}   {row['seconds']:.3f} s to first visible note (previous negative frame {row['previous_frame_s']:.3f} s). Workers averaged {mean:.2f} cores, lowest measured interval {shortest:.2f} cores.")
    load_ok=all(b['load_verified'] for b in boot_load)
    passed=series['all_four_verified'] and load_ok
    lines+=['',f"{series['under_limit']} of 4 verified launches below 82.68 s. Sustained load verified on all four: {load_ok}. Overall timing gate: {'PASS' if passed else 'DID NOT PASS'}."]
    if len(times)==4:
        lines.append(f"Loaded median {median(times):.3f} s, prior quiet median {median(quiet['seconds']):.3f} s. Signed root, optional desktop profile and timing endpoint were matched. The synthetic workload exercises CPU contention.")
    if len(times)==4:
        assert len({r['note'] for r in rows.values() if r['architecture']=='amd64'})==1
    if len(times)==4:
        loaded_runs=[rows[f"amd64/{protocol['profile']}/boot-{t}"] for t in protocol['trials']]
        quiet_runs=[quiet_evidence['verified_runs'][f"amd64/{control_profile}/boot-{t}"] for t in quiet['protocol']['trials']]
        key='container_to_app_services'
        loaded_phase=median(r['guest_stages_s'][key] for r in loaded_runs)
        quiet_phase=median(r['guest_stages_s'][key] for r in quiet_runs)
        lines.append(f"Median container start to app services ready: {loaded_phase:.3f} guest seconds under load and {quiet_phase:.3f} in the quiet series. Guest stage timings use a separate clock from the click-to-frame measurements.")
    x86_notes={r['note'] for r in rows.values() if r['architecture']=='amd64'}
    lines+=['','Saved note verification','',
            f"x86-64 verified note text: {', '.join(sorted(x86_notes)) or 'no verified launches'}.",
            f"After the load workers exited, ARM64 QEMU with two vCPUs and 3072 MiB reopened {arm['note']} in {arm['seconds']:.3f} s.",
            'The audit checked CMS and slot B root hashes, installed APK identity, the first visible screenshot, exact saved text in the list and editor, adjacent tablet panes, and window controls. Physical ARM64 testing remains pending.']
    result=dict(version='1.3.10',slot='B',physical_ARM64='pending',timing_and_load_passed=passed,
                protocol_sha256=sha(path),warmup_cores=warmup,
                load_checks=boot_load,series=series,prior_quiet_times=quiet['seconds'],runs=rows)
    if run_series==9:
        earlier=prior['series']['seconds']
        result['previous_loaded_seconds']=earlier
        preparation=[
                'The x86-64 desktop starts from a powered-off installation where the signed background Android Runtime compilation job finished and recorded its completion marker. Each test checks the marker before starting Android. Each uses a new disk overlay. No guest RAM is restored.',
                'To reproduce preparation on a fresh installation, install and open the app normally. Keep that Android session running until zuno-android-optimize.service logs ZUNO_ANDROID_ART_READY. Shut the guest down cleanly before the cold boot. The icon click still starts Android from a stopped state.',
                'The six packages compiled for speed include Notepad, SystemUI, the launcher, Settings, the phone service and the keyboard. The setup log recorded 74,826 to 119,563 KiB in the Dalvik cache and 24,271 KiB in /data/app before and after.',
                ]
        lines+=['','Optimization and comparison','']
        if madvise or qos:
            lines.append('This candidate used a logically identical copy of the original loaded-control disk with its smaller Android cache. The signed Android maintenance service retained its normal startup policy. SystemUI, the launcher and Notepad had completed ahead-of-time compilation in that baseline.')
        else:
            lines+=preparation
        lines.append(f"Prior loaded series took {earlier} seconds with a median of {median(earlier):.3f} s. The comparison includes differences in host activity between sessions.")
    if ssd:
        stage=read(out/f'{tag}-stage.json')
        lines.append(f"QEMU read a verified single-layer SSD copy of the {stage['source_layers']}-layer installation and a byte-identical runtime pack. Writable SSD overlays were private to each boot. Temporary SSD copies were removed after the tests.")
    if qos:
        lines.append('The four x86 translator threads requested macOS user-initiated scheduling. Each completed boot verified all four thread identities and scheduling-class readbacks. The load workers retained default priority.')
    if madvise:
        lines.append('The guest Linux kernel used transparent huge pages on explicit application advice during these launches. The guest booted with the default always policy before the per-boot change. The receipts include kernel VM counters for each boot.')
    (out/(f'verified-{tag}-results.json' if ssd else 'verified-results.json')).write_text(json.dumps(result,indent=2)+'\n')
    (out/(f'{tag}-results.txt' if ssd else 'results.txt')).write_text('\n'.join(lines)+'\n')
    print('\n'.join(lines))

if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--series',type=int,choices=(8,9),default=8)
    parser.add_argument('--ssd',action='store_true')
    parser.add_argument('--madvise',action='store_true')
    parser.add_argument('--qos',action='store_true')
    args=parser.parse_args()
    main(args.series,args.ssd,args.madvise,args.qos)
