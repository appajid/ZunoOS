"""Audit cold launches on the signed slot and compare matched LZ4 QEMU profiles."""
import argparse
import json
from pathlib import Path
import re
import runpy
from statistics import median
import xml.etree.ElementTree as ET

from PIL import Image
from apk_note_lifecycle import HASH, PACKAGE

scripts = Path(__file__).resolve().parent
audit = runpy.run_path(str(scripts/'report-a4-notepad-cold.py'))
bench = runpy.run_path(str(scripts/'test-a4-app-performance.py'))
read, sha, build = audit['read'], audit['sha'], audit['build']


def verify_run(receipt, root, cms, old, reference, pack_hash, out):
    r = read(receipt)
    folder = receipt.parent
    mode, arch = folder.parent.name, folder.parent.parent.name
    rt = read(folder/'runtime.json')
    assert (r['version'], r['slot'], r['architecture'], r['qemu_profile']) == ('1.3.10','B',arch,mode)
    assert rt == r['runtime'] and rt['slot']=='B' and rt['physical_ARM64']=='pending'
    assert sha(folder/'desktop.serial.log') == rt['serial_sha256']
    assert r['root_verified_after_timing'] and (r['root_sha256'],r['cms_sha256'])==(root,cms)
    assert r['runtime_pack'] == old['runtime_pack']
    if mode == 'lz4-prepared-compact-cache':
        assert r['art_prepared_before_boot']
        original=read(build/'a4-app-performance-r1/amd64/notepad/boot-3/receipt.json')
        assert original['parent']==old['parent']
        assert Path(r['parent'])==bench['assets']/'amd64/notepad/boot-3.qcow2'
    elif mode=='lz4-compact-cache-art-reboot-io':
        previous=out/'amd64/lz4-compact-cache-art-io/boot-2'
        assert read(previous/'receipt.json')['parent']==old['parent']
        assert Path(r['parent'])==Path('/Volumes/Seagate')/('ZunoOS-'+out.name)/'amd64/lz4-compact-cache-art-io/boot-2.qcow2'
    elif mode=='lz4-compact-cache-home-io':
        name='lz4-compact-cache-prepare-home-io'
        receipt_path,=(out/'amd64'/name).glob('boot-*/receipt.json')
        prep=read(receipt_path)
        assert prep['parent']==old['parent'] and prep['root_verified_after_timing']
        assert Path(r['parent'])==Path('/Volumes/Seagate')/('ZunoOS-'+out.name)/'amd64'/name/(receipt_path.parent.name+'.qcow2')
        assert prep['desktop_home']==r['desktop_home'] and r['desktop_home']['apk_sha256']==sha(out/'desktop-home-test.apk')
    elif mode in ('lz4-compact-cache-desktop-prepared-io','lz4-compact-cache-desktop-prepared-ssd-io','lz4-compact-cache-desktop-ssd-madvise-io','lz4-compact-cache-desktop-ssd-qos-io'):
        if 'ssd' in mode:
            tag='qos' if 'qos' in mode else 'madvise' if 'madvise' in mode else 'ssd'
            stage_file=out/f'{tag}-stage.json'
            stage=read(stage_file)
            if 'madvise' in mode:
                assert '[always]' in r['thp_original'] and '[madvise]' in r['thp_applied']
            if 'qos' in mode:
                assert r['qos_plugin_sha256']=='902abb34c188b112f9813842356ed0f6c864a3d41af104dbc190ea981582727c'
                workers=r['qos_workers']
                assert len(workers)==4 and {w[0] for w in workers}==set('0123')
                assert len({w[1] for w in workers})==4 and all(w[3:]==['25','0'] for w in workers)
            assert r['ssd_stage_proof_sha256']==sha(stage_file)
            assert stage['flat_sha256']==rt['rescued_input_sha256'] and stage['pack_sha256']==pack_hash
            assert stage['source']==r['parent'] and stage['qemu_img_compare']=='identical'
        source_case='amd64/lz4-compact-cache-desktop-io/boot-2'
        original=out.parent/'a4-notepad-cold-r8'
        witness=read(original/'verified-results.json')['runs'][source_case]
        prev=original/source_case
        assert sha(prev/'receipt.json')==witness['receipt_sha256']
        assert sha(prev/'desktop.serial.log')==witness['serial_sha256']
        trace=(prev/'desktop.serial.log').read_bytes()
        assert trace.index(b'ZUNO_ANDROID_ART_READY')<trace.index(b'reboot: Power down')
        prior_receipt=read(prev/'receipt.json')
        assert r['window_settings_after']==prior_receipt['window_settings_after']
        if 'prepared' in mode: assert r['art_prepared_before_boot']
        assert (witness['note'],witness['cms_sha256'],witness['root_sha256'])==(reference,cms,root)
        if 'prepared' not in mode:
            assert r['parent']==prior_receipt['parent']
        else:
            assert Path(r['parent'])==Path('/Volumes/Seagate/ZunoOS-a4-notepad-cold-r8')/(source_case+'.qcow2')
    elif mode in ('lz4-compact-cache-desktop-io','lz4-compact-cache-desktop-lowram-io','lz4-compact-cache-desktop-prealloc-io',
                  'lz4-compact-cache-desktop-aot-io','lz4-compact-cache-zygote32-io','lz4-compact-cache-desktop-heap32-io'):
        name='lz4-compact-cache-prepare-window-io'
        setup=out.parent/'a4-notepad-cold-r6' if out.name in ('a4-notepad-cold-r7','a4-notepad-cold-r8','a4-notepad-cold-r9','a4-notepad-cold-r10','a4-notepad-cold-r11') else out
        receipt_path,=(setup/'amd64'/name).glob('boot-*/receipt.json')
        prep=read(receipt_path)
        assert prep['parent']==old['parent'] and prep['root_verified_after_timing']
        assert Path(r['parent'])==Path('/Volumes/Seagate')/('ZunoOS-'+setup.name)/'amd64'/name/(receipt_path.parent.name+'.qcow2')
        assert prep['window_settings_after']==r['window_settings_after']
    elif mode=='lz4-compact-cache-flat-io':
        flat=read(out/'flatten-verification.json')
        assert flat['source']==old['parent'] and r['parent']==flat['flat']
        assert flat['qemu_img_compare']=='identical' and flat['flat_layers']==1
    else:
        assert r['parent']==old['parent']
    assert (rt['guest_vcpus'],rt['guest_memory_mib']) == ((4,4096) if arch=='amd64' else (2,3072))
    assert (rt['guest_vcpus'],rt['guest_memory_mib'],rt['qemu_version']) == tuple(old['runtime'][k] for k in ('guest_vcpus','guest_memory_mib','qemu_version'))
    capacity, flushes = None, None
    if out.name in ('a4-notepad-cold-r3','a4-notepad-cold-r4','a4-notepad-cold-r5','a4-notepad-cold-r6','a4-notepad-cold-r7','a4-notepad-cold-r8','a4-notepad-cold-r9','a4-notepad-cold-r10','a4-notepad-cold-r11'):
        assert r['qmp_guest_resources']==dict(vcpus=rt['guest_vcpus'],ram_bytes=rt['guest_memory_mib']*1048576)
        if mode.endswith('-io'):
            assert r['android_io_thread']['id']=='android-io' and r['android_io_thread']['poll-max-ns']==0
        if mode.endswith(('-dual-io','-flat-io')):
            assert r['os_io_thread']['id']=='os-io' and r['os_io_thread']['poll-max-ns']==0
            assert r['block_device_owners']=={'zuno-os':'/objects/os-io','zuno-droidprofile':'/objects/android-io'}
    if arch=='amd64':
        mapping=r['active_pack']
        assert mapping['table'][11]==mapping['signed_pin'][3]=='4f896e2de94f7c36beb7a153942b401e56bf570398f5cd4907ad71799288d6a3'
        assert 'verity V' in mapping['status']
        flags=set(r['guest_cpu_flags'])
        if 'compact' in mode:
            assert flags.isdisjoint({'la57','erms','fsrm'})
        else:
            assert {'la57','erms','fsrm'} <= flags
        jit=(folder/'tcg-at-window.txt').read_text()
        capacity=int(re.search(r'gen code size\s+\d+/(\d+)',jit)[1])
        flushes=int(re.search(r'TB flush count\s+(\d+)',jit)[1])
        expected_cache=1536 if 'cache1536' in mode else 2048 if 'cache' in mode else None
        assert r['host_tcg_cache_mib_requested']==expected_cache
        if expected_cache:
            assert expected_cache*2**20*.97 < capacity <= expected_cache*2**20
    m=r['measurements']['cold']
    assert 0 < m['preceding_negative_s'] < m['click_to_visible_s'] and int(m['app_pid'])>1
    with Image.open(folder/'cold-ready.png') as image:
        assert bench['recognize'](image.convert('RGB'),True,reference)
    note=r['reopened']
    assert note['apk_sha256']==HASH and note['package']==PACKAGE
    assert note['note_verified_in_reopened_app'] and note['installed_apk_digest_matched'] and note['note']==reference
    for name in ('reopened-list','reopened-note'):
        nodes=ET.parse(folder/(name+'.xml')).findall('.//node')
        assert any(n.get('text')==reference and n.get('package')==PACKAGE for n in nodes)
    assert any(n.get('package')==PACKAGE and n.get('content-desc') in ('Edit','Save') for n in nodes)
    if out.name in ('a4-notepad-cold-r4','a4-notepad-cold-r5','a4-notepad-cold-r6','a4-notepad-cold-r7','a4-notepad-cold-r8','a4-notepad-cold-r9','a4-notepad-cold-r10','a4-notepad-cold-r11'):
        # In the tablet editor the saved text is visible in two adjacent panes.
        boxes=[tuple(map(int,re.findall(r'\d+',n.get('bounds','')))) for n in nodes
               if n.get('package')==PACKAGE and n.get('text')==reference]
        assert any(left[2]<=right[0] and left[1]==right[1] and left[3]==right[3]
                   for left in boxes for right in boxes if len(left)==len(right)==4)
    assert not list(folder.glob('*-warning.xml'))
    assert sha(folder/'notepad-reopened.png')==rt['screenshots']['notepad-reopened']['png_sha256']
    row=dict(architecture=arch, profile=mode, folder=str(folder.relative_to(out)), boot=r['boot_id'],
                seconds=m['click_to_visible_s'], previous_frame_s=m['preceding_negative_s'],
                note=reference, apk_sha256=HASH, root_sha256=root, cms_sha256=cms, pack_sha256=pack_hash,
                guest_mib=rt['guest_memory_mib'], vcpus=rt['guest_vcpus'], cpu=r['cpu_model'],
                translation_capacity_bytes=capacity, translation_flushes=flushes,
                serial_sha256=rt['serial_sha256'], receipt_sha256=sha(receipt))
    if out.name in ('a4-notepad-cold-r4','a4-notepad-cold-r5','a4-notepad-cold-r6','a4-notepad-cold-r7','a4-notepad-cold-r8','a4-notepad-cold-r9','a4-notepad-cold-r10','a4-notepad-cold-r11') and arch=='amd64':
        serial=(folder/'desktop.serial.log').read_text(errors='replace')
        markers=('ZUNO_APK_START task=launch','Starting up container for a new session',
                 'ZUNO_ANDROID_APP_SERVICES_READY','ZUNO_ANDROID_TABLET task=')
        stamps=[float(re.search(r'^\[\s*([\d.]+)\][^\n]*?'+re.escape(m),serial,re.M)[1]) for m in markers]
        assert stamps==sorted(stamps)
        row['guest_stages_s']=dict(zip(('before_container','container_to_app_services','app_services_to_tablet'),
                                       [round(b-a,3) for a,b in zip(stamps,stamps[1:])]))
    return row


def publish(candidate, series=2):
    prior=build/f'a4-notepad-cold-r{series-1}'
    out=build/f'a4-notepad-cold-r{series}'
    previous=read(prior/'verified-results.json')
    control_mode='lz4' if series==2 else previous['candidate']
    previous_times=[r['cold_s' if series==2 else 'seconds'] for r in previous['runs'] if r['profile']==control_mode]
    target=median(previous_times)
    assert round(target,2)=={2:89.45,3:88.20,4:82.68}[series]
    rows=[]
    for arch in ('amd64','arm64'):
        root,cms=audit['verify_release'](arch)
        old_row=next(r for r in previous['runs'] if r.get('arch',r.get('architecture'))==arch and r['profile']==(control_mode if arch=='amd64' else 'standard'))
        old_receipt=prior/old_row.get('evidence',old_row.get('folder'))/'receipt.json'
        assert sha(old_receipt)==old_row['receipt_sha256']
        old=read(old_receipt)
        pack_hash=sha(Path(old['runtime_pack']))
        assert pack_hash==old_row.get('runtime_pack_sha256',old_row.get('pack_sha256'))
        for f in sorted((out/arch).glob('*/*/receipt.json')):
            rows.append(verify_run(f,root,cms,old,old_row['note'],pack_hash,out))
    assert len(rows)==len({r['boot'] for r in rows})
    arm,=[r for r in rows if r['architecture']=='arm64']
    def times(mode):
        return [r['seconds'] for r in rows if r['profile']==mode]
    controls,after=times(control_mode),times(candidate)
    assert len(controls)==3 and len(after)==3
    new,control=median(after),median(controls)
    passed=new<target and new<control
    checked_profile=read(out/'profile-readback.json')
    assert checked_profile['script_sha256']==sha(out/'launch-x86-64.sh')
    assert checked_profile['vcpus']==4 and checked_profile['guest_bytes']==4*2**30
    assert Path(checked_profile['readonly_android_pack']).is_file()
    if series>=3 and candidate.endswith('-io'):
        assert checked_profile['media_config_sha256']==sha(out/'Android-Notepad-x86-64.qemu.conf')
        assert (checked_profile['io_thread'],checked_profile['poll_max_ns'])==('android-io',0)
    if candidate.endswith(('-dual-io','-flat-io')):
        assert checked_profile['block_device_owners']=={'zuno-os':'/objects/os-io','zuno-droidprofile':'/objects/android-io'}
    result=dict(version='1.3.10',slot='B',candidate=candidate,target_met=passed,historical_times_s=previous_times,
                historical_median_s=target,control_times_s=controls,control_median_s=control,
                candidate_times_s=after,candidate_median_s=new,below_threshold=sum(n<round(target,2) for n in after),
                reduction_s=round(target-new,3),reduction_pct=round((target-new)*100/target,2),
                control_reduction_pct=round((control-new)*100/control,2),profile_readback=checked_profile,arm64_note_verified=True,physical_ARM64='pending',runs=rows)
    if series==4:
        pilot=out/'amd64-lz4-compact-cache-dual-io-1.log'
        pilot_log=pilot.read_text()
        assert 'AssertionError' in pilot_log and 'A4_APP_PERFORMANCE_PASS' not in pilot_log
        result['tablet_layout_verified_on_both_architectures']=True
        result['incomplete_trial']=dict(log=pilot.name,sha256=sha(pilot),reason='The host reported a shared numeric thread ID. Disk ownership and editor verification were incomplete.')
    numbers=lambda values:', '.join(f'{v:.2f}' for v in values)
    lines=['ZunoOS 1.3.10 — Android Notepad cold launch in QEMU','',
           f'Historical LZ4 control: {numbers(previous_times)} s. Median {target:.2f} s.',
           f'Fresh LZ4 control: {numbers(controls)} s. Median {control:.2f} s.',
           f'{candidate}: {numbers(after)} s. Median {new:.2f} s; {result["below_threshold"]}/{len(after)} boots below {target:.2f} s.',
           f'Difference from the historical median: {target-new:.2f} s ({result["reduction_pct"]:.1f}%).',
           f'Difference from the fresh control median: {control-new:.2f} s ({result["control_reduction_pct"]:.1f}%).','',
           f'ARM64 HVF: original note {arm["note"]} reopened; cold launch {arm["seconds"]:.2f} s.',
           'Physical ARM64 testing is pending.','',
           'All x86-64 tests used four Q35 TCG vCPUs, 4096 MiB guest RAM, the same signed slot B and read-only LZ4 media.',
           'ARM64 used its existing two-vCPU, 3072 MiB profile. Tests ran sequentially on the same host.',
           'A fresh guest boot preceded each click. The Android service, framework and app were stopped.',
           'The host timer ended on the first captured frame showing the saved note. The editor was then opened',
           'and the original text verified. The host filesystem cache could persist. No VM memory snapshots were used.',
           ('The separate prepared trial uses a powered-off descendant after the built-in Android compiler completed.'
            if series==2 else 'The I/O-thread profile assigns the read-only Android block device its own QEMU thread with busy polling disabled.'),
           'The selected profile and controls use the same original powered-off installation and need no preparation.',
           'The compact CPU removes LA57, ERMS and FSRM. Cache profiles use a 2048 MiB host translation cache.',
           'The additional host cache capacity is separate from guest RAM. Each x86 receipt includes actual cache capacity and flushes.',
           'The signed root, public update CMS, runtime digest, active x86 verity pin, APK digest, editor UI and image captures were checked.',
           'The provided launch-x86-64.sh supplies the tested CPU, accelerator, guest resources and read-only Android media.',
           'Use it in place of those arguments in the existing QEMU invocation and pass the guest boot disk, display and inputs.',
           'A paused-QEMU readback verified four vCPUs, 4 GiB, disabled CPU flags, media path, serial and read-only attachment.',
           'Overlays are on Seagate; individual logs, screenshots and receipts are on Macintosh HD2.','',
           'Run observations']
    if candidate.endswith(('-dual-io','-flat-io')):
        lines.insert(lines.index('Run observations'), 'The candidate also assigns the OS and encrypted user-state disk to a second host I/O thread with busy polling disabled.')
    if series==4:
        decision=('The candidate met both timing thresholds.' if passed else
                  'The candidate did not improve on both medians. Retain the previously qualified launcher.')
        lines[2:2]=[decision,'']
        lines.insert(lines.index('Run observations'),'The editor showed the saved text in adjacent list and detail panes on both architectures.')
        observations=lines.index('Run observations')
        lines.pop(observations)
        lines+=['The first dual-thread pilot timed the window but stopped before the editor check. The corrected checks verify distinct QEMU objects and each disk owner. It produced no completed receipt and is excluded from the timings.']
        if (out/'flatten-verification.json').exists():
            flat=read(out/'flatten-verification.json')
            lines+=[f'The extra flat-disk experiment uses one independently compared QCOW2 base ({flat["flat_file_bytes"]:,} bytes) instead of the seven-layer chain. Both contain identical logical sectors.']
            result['flattened_disk']=flat
        for mode,name in (('lz4-compact-cache-flat-io','Flattened guest disk'),
                          ('lz4-compact-cache1536-io','1536 MiB host translation cache')):
            trials=[r for r in rows if r['profile']==mode]
            if len(trials)==1:
                trial=trials[0]
                lines.append(f'{name}, one exploratory cold boot: {trial["seconds"]:.3f} s. QEMU translation-cache flushes before the window appeared: {trial["translation_flushes"]}.')
        stages=[r['guest_stages_s'] for r in rows if r['profile']==candidate]
        typical={k:median(stage[k] for stage in stages) for k in stages[0]}
        result['candidate_median_guest_stages_s']=typical
        lines.append(f'Timed in the guest serial log, candidate median intervals were {typical["before_container"]:.2f} s from launch request to container start, {typical["container_to_app_services"]:.2f} s from container start to app services ready, and {typical["app_services_to_tablet"]:.2f} s from services ready to the tablet window marker. The host click-to-visible timer is independent.')
        lines+=['','Run observations']
    for r in rows:
        lines.append(f"{r['folder']}  {r['seconds']:.3f} s  {r['note']}")
    (out/'Verification.txt').write_text('\n'.join(lines)+'\n')
    (out/'verified-results.json').write_text(json.dumps(result,indent=2)+'\n')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('profile')
    p.add_argument('--series',type=int,choices=(2,3,4),default=2)
    args=p.parse_args()
    publish(args.profile,args.series)
