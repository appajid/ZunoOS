"""Audit independent cold boots of the signed app against a per-launch time limit."""
import json
import re
from pathlib import Path
import runpy
import xml.etree.ElementTree as ET

audit = runpy.run_path(str(Path(__file__).with_name('report-a4-notepad-cold-comparison.py')))
read, sha, build = audit['read'], audit['sha'], audit['build']
out = build / 'a4-notepad-cold-r6'
baseline = build / 'a4-notepad-cold-r3'
limit = 82.68

def main():
    history=read(baseline/'verified-results.json')
    rows=[]
    incomplete=[]
    for arch in ('amd64','arm64'):
        root,cms=audit['audit']['verify_release'](arch)
        mode=history['candidate'] if arch=='amd64' else 'standard'
        old=next(r for r in history['runs'] if r['architecture']==arch and r['profile']==mode)
        reference=baseline/old['folder']/'receipt.json'
        assert sha(reference)==old['receipt_sha256']
        prior=read(reference)
        pack=sha(Path(prior['runtime_pack']))
        assert pack==old['pack_sha256']
        for folder in sorted((out/arch).glob('*/boot-*')):
            receipt=folder/'receipt.json'
            if not receipt.exists():
                incomplete.append(str(folder.relative_to(out)))
                continue
            row=audit['verify_run'](receipt,root,cms,prior,old['note'],pack,out)
            r=read(receipt)
            controls={n.get('content-desc') for n in ET.parse(folder/'reopened-note.xml').iter('node') if n.get('package')==audit['PACKAGE']}
            row['window_controls']={'Minimize','Maximize','Close'}<=controls
            row['within_limit']=row['seconds']<limit
            if 'before_click' in r:
                before,after=r['before_click'],r['after_visible']
                row['load_1m_before_after']=[before['host_load'][0],after['host_load'][0]]
                row['host_swapins_pages']=after['host_vm_pages']['Swapins']-before['host_vm_pages']['Swapins']
                row['host_swapouts_pages']=after['host_vm_pages']['Swapouts']-before['host_vm_pages']['Swapouts']
                row['guest_read_mib']={disk:round((stats['rd_bytes']-before['guest_disks'][disk]['rd_bytes'])/2**20,1)
                                       for disk,stats in after['guest_disks'].items()}
            diag=folder/'android-startup-diagnostics.txt'
            if diag.is_file():
                log=diag.read_text()
                row['boot_diagnostics']=dict(sha256=sha(diag),
                    secondary_and_primary_class_preloads=re.findall(r'preloaded (\d+) classes in (\d+)ms',log),
                    webview_relro_timeout='Timed out waiting for relro creation' in log,
                    monitor_contention_lines_in_filtered_tail=log.count('Long monitor contention'))
            for key in ('original_runtime_readahead_sectors','runtime_readahead_kib','guest_startup_priority','guest_priority_helper_sha256','desktop_home','qemu_preallocated_bytes','tcg_threading','qos_workers','temporary_ssd_media','window_settings_after','android_service_properties'):
                if key in r: row[key]=r[key]
            rows.append(row)
    assert len(set(r['boot'] for r in rows))==len(rows)
    arm,=[r for r in rows if r['architecture']=='arm64']
    assert arm['window_controls']
    groups={}
    for row in rows:
        if row['architecture']=='amd64':
            groups.setdefault(row['profile'],[]).append(row)
    winners=[]
    for name,runs in groups.items():
        if (len(runs)>=4 and not any('/'+name+'/' in problem for problem in incomplete)
                and [Path(r['folder']).name for r in runs]==[f'boot-{n}' for n in range(1,len(runs)+1)]
                and all(r['within_limit'] and r['window_controls'] for r in runs)):
            winners.append(name)
    failures={}
    for rel in incomplete:
        folder=out/rel
        sources={'lz4-compact-cache-prepare-window-io':'prepare-window-1.log',
                 'lz4-compact-cache-art-priority-io':'priority-1.log',
                 'lz4-compact-cache-home-io':'lz4-compact-cache-home-io-1.log'}
        source=sources.get(folder.parent.name)
        if source and (out/source).is_file():
            log=(out/source).read_text()
            failures[rel]=dict(log=source,sha256=sha(out/source),last_line=log.strip().splitlines()[-1])
            if (folder/'cold-timeout.png').exists():
                failures[rel]['timeout_image_sha256']=sha(folder/'cold-timeout.png')
    result=dict(signed_version='1.3.10',slot='B',limit_s=limit,required_consecutive_boots=4,
                qualifying_profiles=winners,consistent_target_met=bool(winners),physical_ARM64='pending',
                runs=rows,incomplete_folders=incomplete,failed_attempts=failures)
    (out/'verified-results.json').write_text(json.dumps(result,indent=2)+'\n')
    lines=['ZunoOS signed 1.3.10, slot B | Android Notepad cold launch','',
           'x86-64 QEMU performance','',
           'Acceptance requires four consecutive independent launches under 82.68 s with the saved note and desktop window controls.',
           'Qualified profiles: '+(', '.join(winners) if winners else 'none')+'.','',
           'Seconds from desktop icon click to the first captured frame visibly containing the original note:']
    for name,runs in groups.items():
        times=', '.join(f"{r['seconds']:.3f}" for r in runs)
        lines.append(f'{name}   {times}')
    if incomplete:
        lines+=['','Attempts without a complete receipt:']
        for folder in incomplete:
            lines.append(folder+'   '+failures.get(folder,{}).get('log','See run folder.'))
    lines+=['','Saved-note verification','',f"x86-64   {groups[next(iter(groups))][0]['note']}",
            f"ARM64    {arm['note']} ({arm['seconds']:.3f} s, two vCPUs and 3 GiB, QEMU HVF)",
            'Each completed receipt passed screenshot OCR, note text in adjacent list and editor panes, and installed APK identity.',
            'Window controls, guest phase timings and available host counters are recorded separately by run in verified-results.json.',
            'Physical ARM64 testing remains pending.','',
            'Comparability','',
            'Each four-vCPU, 4096 MiB x86-64 Q35 guest cold-booted under TCG on the same Apple Silicon host. Android and Notepad were stopped before the click.',
            'Timers use host monotonic time. A screenshot without the note preceded each positive frame. Host filesystem caches could persist between boots.',
            'The audit verified the enrolled update certificate and CRL, signed CMS, root file, running slot B root, and active x86 Android verity mapping.',
            'Volatile Android state and guest RAM were never restored from a snapshot. See individual receipts for powered-off disk lineage and profile options.']
    home_failure=out/'amd64/lz4-compact-cache-home-io/boot-1'
    if (home_failure/'cold-timeout.png').exists():
        trace=(home_failure/'desktop.serial.log').read_text(errors='replace')
        assert 'ZUNO_APK_OPENING_WINDOW' in trace and 'ZUNO_APK_LAUNCHED' not in trace
        assert 'TimeoutError: cold visible data row' in (out/'lz4-compact-cache-home-io-1.log').read_text()
        lines+=['','The experimental Android HOME remained visible at the 600 s timeout. The signed launcher reached its window-opening step. The saved note never appeared in this trial, so it failed the functional and timing gates.']
    previous=read(build/'a4-notepad-cold-r5/verified-results.json')
    art=[r for r in previous['runs'] if r['profile']=='lz4-compact-cache-art-io']
    assert len(art)==4
    lines+=['','Slow-boot investigation','',
            'Earlier ART trials, from the container start to Android app services ready:']
    for r in art:
        phase=r['guest_stages_s']['container_to_app_services']
        lines.append(f"{r['seconds']:.3f} s to visible note; {phase:.3f} guest seconds for Android services.")
    lines+=['All four recorded zero QEMU translation-cache flushes. The extension was distributed across Android boot stages.',
            'Guest phase timestamps and the host monotonic click timer use different clocks.',
            'The first qualifying screenshot and post-click Android UI checks used the same method as the control.']
    diagrows=[r for r in rows if r.get('boot_diagnostics',{}).get('webview_relro_timeout')]
    if diagrows:
        lines+=['Android reported a WebView RELRO preparation timeout during '+str(len(diagrows))+
                ' captured boot traces. Window Manager and Activity Manager also reported lock contention. These are observations; their individual contributions to wall time have not been isolated.']
    lines+=['','Tested changes','',
            'art-io is the earlier optional ART profile. qos-io raised the four translator threads to user-initiated scheduling on macOS. serial-io shared one translator thread among the four guest CPUs.',
            'art-lowmem-io enabled ART low-memory behavior. art-ssd-io used an internally staged, logically identical guest disk and byte-identical Android media. The setup comparison could warm host file caches. Temporary SSD files were removed after the trial.',
            'art-readahead32-io narrowed the raw and verified Android block-device read-ahead windows to 32 KiB. The signed verity mapping and its root pin remained in force.',
            'desktop-prealloc-io combines the reduced-animation/freeform settings and ART values with preallocated guest RAM. Each confirmation starts from the same powered-off prepared installation.',
            'art-prealloc-io committed the full four GiB of guest RAM when starting QEMU. None of these settings alters the signed OS root.',
            'prepare-window and prepare-home are setup boots. Their timings precede their respective changes. A setup failure was retained, and settings checks were moved into the live editor callback before container teardown.',
            'desktop-io uses three zero animation scales and enables resizable/freeform windows. desktop-lowram-io also enables Android low-RAM mode. Each timing starts from an independently booted copy of the same powered-off prepared installation.',
            'home-io installs an unprivileged test APK as the Android HOME handler in the disposable desktop guest. Its button opens the original Lineage launcher. The host ZunoOS icon still launches the original Notepad package.',
            'art-priority-io temporarily adjusts nice values for Android UI and background startup threads. The helper records changes, checks process identities and restores surviving threads.',
            'The APK uses a one-off Android test signer. It is independent of the enrolled ZunoOS release key.',
            'LineageOS 20 SystemServer starts the secondary preload for 32-bit WebView support: https://github.com/LineageOS/android_frameworks_base/blob/lineage-20.0/services/java/com/android/server/SystemServer.java']
    busy=[r for r in rows if r.get('load_1m_before_after')]
    animation_runs=groups.get('lz4-compact-cache-desktop-io',[])
    if len(animation_runs)>=2:
        lines+=['','Same-profile fast/slow comparison','',
                'Guest seconds for class preload, SystemServer to package manager ready, package manager to activity manager ready, then activity manager to screen enable:']
        for r in animation_runs:
            events=(out/r['folder']/'android-boot-events.txt').read_text()
            def timestamp(marker):
                return float(re.search(r'^\s*([\d.]+).*? '+marker+r':',events,re.M)[1])
            stages=[('boot_progress_preload_start','boot_progress_preload_end'),('boot_progress_system_run','boot_progress_pms_ready'),
                    ('boot_progress_pms_ready','boot_progress_ams_ready'),('boot_progress_ams_ready','wm_boot_animation_done')]
            intervals=', '.join(f'{timestamp(b)-timestamp(a):.2f}' for a,b in stages)
            loads=r['load_1m_before_after']
            lines.append(f"{Path(r['folder']).name}  {r['seconds']:.3f} s to the note. Guest phases {intervals} s. Host 1-min load {loads[0]:.2f} to {loads[1]:.2f}.")
    if busy:
        peak=max(busy,key=lambda r:max(r['load_1m_before_after']))
        lo,hi=peak['load_1m_before_after']
        lines+=['','Host load during the slow boots','',
                f"The {peak['profile']} trial took {peak['seconds']:.3f} s. Host one-minute load was {lo:.2f} at the click and {hi:.2f} at the visible note.",
                'Host load and paging counters cover the entire Mac. The trials do not establish how much delay came from competing host work.']
    lines+=['','Release decision','',
            ('Qualified profiles: '+', '.join(winners) if winners else 'Keep the existing signed 1.3.10 release profile. The independent four-boot latency gate remains open.'),
            'Re-run the evidence audit from the ZunoOS source directory with python3 scripts/report-a4-notepad-consistency.py.',
            'HD2 contains the receipts, screenshots, boot events and test sources. Bulk disposable guest overlays were kept on Seagate.']
    (out/'Verification.txt').write_text('\n'.join(lines)+'\n')

if __name__=='__main__':
    main()
