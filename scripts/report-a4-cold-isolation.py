"""Check the signed image, visible note and timing for each prospectively declared series."""
import json
from pathlib import Path
import runpy
import re
import statistics
from xml.etree import ElementTree

audit=runpy.run_path(str(Path(__file__).with_name('report-a4-notepad-cold-comparison.py')))
build,read,sha=audit['build'],audit['read'],audit['sha']
out=build/'a4-notepad-cold-r7'
baseline=build/'a4-notepad-cold-r3'

def audit_receipts(out=out):
    rows={}
    history=read(baseline/'verified-results.json')
    for arch in ('amd64','arm64'):
        root,cms=audit['audit']['verify_release'](arch)
        profile='standard' if arch=='arm64' else history['candidate']
        original=next(r for r in history['runs'] if r['architecture']==arch and r['profile']==profile)
        receipt=baseline/original['folder']/'receipt.json'
        assert sha(receipt)==original['receipt_sha256']
        old=read(receipt)
        pack=sha(Path(old['runtime_pack']))
        assert pack==original['pack_sha256']
        for receipt in sorted((out/arch).glob('*/boot-*/receipt.json')):
            folder=receipt.parent
            r=read(receipt)
            row=audit['verify_run'](receipt,root,cms,old,original['note'],pack,out)
            controls={n.get('content-desc') for n in ElementTree.parse(folder/'reopened-note.xml').iter('node')
                      if n.get('package')==audit['PACKAGE']}
            assert {'Minimize','Maximize','Close'}<=controls
            row['tablet_and_window_controls_verified']=True
            samples=read(folder/'host-samples.json')
            row['host_load_start_end']=[samples[0]['host_load_1m'],samples[-1]['host_load_1m']]
            if all('qemu_cpu_ticks' in s for s in samples):
                cpu=samples[-1]['qemu_cpu_s']-samples[0]['qemu_cpu_s']
                row['approx_qemu_cores']=round(cpu/row['seconds'],2)
            for k in ('Swapins','Swapouts'):
                row['host_'+k.lower()+'_pages']=r['after_visible']['host_vm_pages'][k]-r['before_click']['host_vm_pages'][k]
            rows[row['folder']]=row
    assert len({row['boot'] for row in rows.values()})==len(rows)
    return rows

def summarize(protocol,rows):
    attempts=protocol['attempts']
    trials=protocol['trials']
    assert len(trials)==4 and trials==list(range(trials[0],trials[0]+4))
    assert [a['trial'] for a in attempts]==trials[:len(attempts)]
    last=protocol['declared_utc']
    times=[]
    for a in attempts:
        assert last<=a['started_utc']<=a['finished_utc']
        last=a['finished_utc']
        folder=f"amd64/{protocol['profile']}/boot-{a['trial']}"
        if 'seconds' in a:
            row=rows[folder]
            assert a['seconds']==row['seconds']
            times.append(a['seconds'])
    good=sum(t<protocol['strict_limit_s'] for t in times)
    return dict(protocol=protocol,seconds=times,under_limit=good,
                all_four_verified=good==4 and len(attempts)==4)

def main():
    rows=audit_receipts()
    series=[summarize(read(p),rows) for p in sorted(out.glob('quiet-series-*.json'))]
    arm=rows['arm64/standard/boot-1']
    control=rows['amd64/lz4-compact-cache-desktop-io/boot-1']
    missing=sorted(str(p.relative_to(out)) for p in out.glob('*/*/boot-*') if not (p/'receipt.json').exists())
    result=dict(version='1.3.10',slot='B',physical_ARM64='pending',series=series,verified_runs=rows,
                folders_without_receipt=missing)
    (out/'verified-results.json').write_text(json.dumps(result,indent=2)+'\n')
    lines=['ZunoOS 1.3.10 Android Notepad cold launches','',
           'The target is four consecutive launches below 82.68 seconds on x86-64 QEMU with four vCPUs and 4096 MiB.',
           'The fixed desktop profile used the signed slot B root and its pinned LZ4 Android runtime, Android Runtime heap start of 16 MiB and JIT threshold of 30000, three animation scales at zero, and resizable freeform windows. QEMU used its compact x86 CPU model, a 2 GiB translation-cache limit and a dedicated nonpolling Android I/O thread.',
           'Each run starts from a powered-off installation. Timing starts at the desktop icon click and ends at the first captured frame showing the original note. Host file caches can persist between boots.',
           '',f"Control before the user paused competing builds: {control['seconds']:.3f} s.",'']
    for s in series:
        protocol=s['protocol']
        lines += [protocol['profile'],f"Completed attempts {len(protocol['attempts'])}/4. Under the limit {s['under_limit']}/4."]
        for a in protocol['attempts']:
            folder=f"amd64/{protocol['profile']}/boot-{a['trial']}"
            if folder in rows:
                r=rows[folder]
                phases=r['guest_stages_s']
                lines.append(f"Boot {a['trial']}: {r['seconds']:.3f} s to note, {phases['container_to_app_services']:.3f} guest seconds from container start to app services ready, {r.get('approx_qemu_cores','unavailable')} approximate host CPU cores delivered to QEMU.")
            else:
                lines.append(f"Boot {a['trial']}: {a.get('error','unfinished')}")
        if s['seconds']:
            lines.append(f"Median of verified times: {statistics.median(s['seconds']):.3f} s.")
        if len(s['seconds'])==4 and protocol['profile']==control['profile']:
            runs=[rows[f"amd64/{protocol['profile']}/boot-{trial}"] for trial in protocol['trials']]
            stage='container_to_app_services'
            lower,upper=min(r['guest_stages_s'][stage] for r in runs),max(r['guest_stages_s'][stage] for r in runs)
            lines.append(f"Container start to Android app services ready accounted for {lower:.3f} to {upper:.3f} guest seconds, versus {control['guest_stages_s'][stage]:.3f} in the earlier control. One pre-pause control cannot establish the causal effect of stopping other builds.")
            lines.append('Four-run timing target met under the measured conditions.' if s['all_four_verified'] else 'Four-run timing target missed under the measured conditions.')
        lines.append('')
    lines+=['Saved notes','',
            f"x86-64 reopened {control['note']}. ARM64 reopened {arm['note']} in {arm['seconds']:.3f} s using QEMU HVF with two vCPUs and 3072 MiB.",
            'Verification covered the enrolled update signature and signed root, screenshot text, exact editor contents in tablet layout, window controls and installed APK digest. Physical ARM64 testing remains pending.',
            '','Isolation limits','',
            'One-minute load and swap counters cover the entire Mac. Approximate CPU cores are accumulated QEMU CPU seconds divided by click-to-frame wall time. Guest boot events use a different clock.',
            'All prospectively declared attempts are included. Other profiles, the pre-pause control and incomplete diagnostics are recorded separately in verified-results.json.']
    measured=[r for r in rows.values() if r['architecture']=='amd64']
    if measured:
        lines+=['','Startup observations','']
        for r in measured:
            folder=out/r['folder']
            path=folder/'android-boot-events.txt'
            events={}
            if path.exists():
                for stamp,event in re.findall(r'^\s*([0-9.]+)\s+\d+\s+\d+ I (boot_progress_ams_ready|wm_boot_animation_done):',path.read_text(),re.M):
                    events[event]=float(stamp)
            if len(events)==2:
                elapsed=events['wm_boot_animation_done']-events['boot_progress_ams_ready']
                lines.append(f"{r['folder']} took {elapsed:.3f} guest seconds from activity-manager readiness to screen enable.")
        cgroup_files=[out/r['folder']/'android-cgroups.txt' for r in measured]
        if any(f.is_file() and 'Failed to open /dev/cpuset/top-app/cgroup.procs' in f.read_text() for f in cgroup_files):
            lines.append('Android logged failures applying its top-app cpuset profile on the unified cgroup guest. The timings do not directly measure the cost of that mismatch.')
        if missing:
            lines.append('See folders_without_receipt for unqualified attempts. The 32-bit-only experiment timed out when the original note failed to appear within 180 seconds.' if
                         (out/'amd64/lz4-compact-cache-zygote32-io/boot-1/cold-timeout.png').is_file() else 'Unqualified attempts are listed in the JSON report.')
    (out/'results.txt').write_text('\n'.join(lines)+'\n')
    print('\n'.join(lines))

if __name__=='__main__':
    main()
