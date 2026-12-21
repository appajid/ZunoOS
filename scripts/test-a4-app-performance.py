"""Measure launch to rendered app content and whole-guest idle RAM on signed slot B."""
import argparse
import base64
import fcntl
import io
import os
import json
import re
import shlex
import shutil
from contextlib import ExitStack
from pathlib import Path
import runpy
import statistics
import subprocess
import tempfile
import time

from PIL import Image, ImageOps
import apk_note_lifecycle
from test_desktop import chord, move

scripts = Path(__file__).resolve().parent
qa = runpy.run_path(str(scripts/'test-third-party-apk.py'))
desktop = qa['DESKTOP']
build = (scripts.parent/'build').resolve()
signed = build/'a4-uninstall-ab-r1'
out = build/'a4-app-performance-r1'
assets = Path('/Volumes/Seagate/ZunoOS-a4-app-performance-r1')


def read(path):
    return json.loads(path.read_bytes())


def idle(cmd):
    # Capture cumulative ticks along with each RAM reading to quantify background activity.
    raw = cmd("sleep 15; for i in 1 2 3 4 5 6 7; do "
              "awk '/^MemTotal:|^MemAvailable:|^SwapTotal:|^SwapFree:/ {printf \"%s \",$2}' /proc/meminfo; "
              "head -1 /proc/stat; if [ \"$i\" -lt 7 ]; then sleep 2; fi; done",timeout=100)
    samples=[]
    for line in raw.splitlines():
        left,cpu=line.split('cpu ')
        total,available,swap,swap_free=map(int,left.split())
        ticks=list(map(int,cpu.split()))[:8]
        samples.append(dict(total_kib=total,available_kib=available,used_mib=(total-available)/1024,
                            swap_used_kib=swap-swap_free,total_ticks=sum(ticks),idle_ticks=ticks[3]+ticks[4]))
    assert len(samples)==7
    first,last=samples[0],samples[-1]
    return dict(median_used_mib=statistics.median(x['used_mib'] for x in samples), samples=samples,
                busy_pct=100*(1-(last['idle_ticks']-first['idle_ticks'])/(last['total_ticks']-first['total_ticks'])))


def recognize(im, android, reference):
    # Read the actual data row, so a splash screen or an empty window cannot stop the timer.
    color=(0,153,204) if android else (128,128,128)
    anchor=next((y for y in range(0,380) if im.getpixel((500,y))==color and im.getpixel((500,y+18))==color),None)
    if anchor is None: return ''
    left=next((x for x in range(500) if im.getpixel((x,anchor))==color and im.getpixel((x+1,anchor))==color),None)
    if left is None: return ''
    offsets=(10,69,313,106) if android else (18,157,106,175)
    a,b,c,d=offsets
    box=(left+a,anchor+b,left+c,anchor+d)
    crop=im.crop(box).convert('L')
    if android: crop=ImageOps.invert(crop)
    crop=ImageOps.autocontrast(crop).resize((crop.width*4,crop.height*4))
    buf=io.BytesIO()
    ImageOps.expand(crop,border=20,fill='white').save(buf,format='PNG')
    text=subprocess.run(['tesseract','stdin','stdout','--psm','7'], input=buf.getvalue(),
                        capture_output=True,check=True).stdout.decode().strip()
    return text if reference.lower() in ''.join(text.lower().split()) else ''


# Waydroid reads these properties from its generated base configuration on startup.
# The system partition and the authenticated runtime pack stay read-only.
SERVICE_PROFILES = {
    'lz4-compact-cache-art-io': {'dalvik.vm.jitthreshold':'30000','dalvik.vm.heapstartsize':'16m'},
    'lz4-compact-cache-lowram-io': {'ro.config.low_ram':'true'},
    'lz4-compact-cache-art-lowmem-io': {'dalvik.vm.extra-opts':'-XX:LowMemoryMode',
                                       'dalvik.vm.jitthreshold':'30000','dalvik.vm.heapstartsize':'16m'},
    'lz4-compact-cache-desktop-heap32-io': {'dalvik.vm.heapstartsize':'32m'},
    'lz4-compact-cache-desktop-aot-io': {'dalvik.vm.usejit':'false','dalvik.vm.heapstartsize':'32m'},
    'lz4-compact-cache-zygote32-io': {'ro.zygote':'zygote32','ro.product.cpu.abilist':'x86',
                                      'ro.product.cpu.abilist32':'x86','ro.product.cpu.abilist64':''},
    'lz4-compact-cache-lowgfx-io': {'ro.config.avoid_gfx_accel':'true'},
}

def apply_service_properties(cmd, properties):
    config='/state/zuno-android/waydroid_base.prop'
    cfg='/state/zuno-android/waydroid.cfg'
    for key,value in properties.items():
        awk = ('/^\\[/{section=($0=="[properties]"); if(section){seen=1; print; print key " = " val; next}} '
               '{entry=$0; sub(/[ \\t]*=.*/, "", entry); if (!section || entry!=key) print} '
               'END{if(!seen){print "[properties]"; print key " = " val}}')
        cmd(f"test -s {cfg} && awk -v key={shlex.quote(key)} -v val={shlex.quote(value)} "
            f"{shlex.quote(awk)} {cfg} > {cfg}.zuno-tmp && chmod --reference={cfg} {cfg}.zuno-tmp && mv {cfg}.zuno-tmp {cfg}")
        # Replace the setting on the per-boot, disposable encrypted overlay.
        pattern='^'+key.replace('.',r'\.')+'='
        cmd(f'test -s {config} && sed -i {shlex.quote("/"+pattern+"/d")} {config} && '
            f'echo {shlex.quote(key+"="+value)} >> {config}')

def startup_counters(q):
    vm=subprocess.check_output(['/usr/bin/vm_stat'],text=True)
    fields=('Pages free','Pageins','Pageouts','Swapins','Swapouts','Compressions','Decompressions')
    memory={name:int(re.search(r'^'+name+r':\s+(\d+)',vm,re.M)[1]) for name in fields}
    disks={disk['device']:{name:disk['stats'][name] for name in ('rd_bytes','rd_operations','rd_total_time_ns','wr_bytes','wr_total_time_ns')}
           for disk in q.execute('query-blockstats') if disk.get('device') in ('zuno-os','zuno-droidprofile')}
    return dict(host_vm_pages=memory,host_load=os.getloadavg(),guest_disks=disks)


def run(arch,app,trial,notepad_cold_profile=None,cold_series=1,load_sample=None,ssd_stage=None,trace_services=False):
    small_reads=notepad_cold_profile=='lz4-compact-cache-art-readahead32-io'
    prioritize=notepad_cold_profile=='lz4-compact-cache-art-priority-io'
    preallocate=notepad_cold_profile in ('lz4-compact-cache-art-prealloc-io','lz4-compact-cache-desktop-prealloc-io')
    stage_home=notepad_cold_profile=='lz4-compact-cache-prepare-home-io'
    test_home=notepad_cold_profile=='lz4-compact-cache-home-io'
    home_package='org.zunoos.qemu.home'
    home_component=home_package+'/.Home'
    prepare_window=notepad_cold_profile=='lz4-compact-cache-prepare-window-io'
    window_profile=notepad_cold_profile in ('lz4-compact-cache-desktop-io','lz4-compact-cache-desktop-lowram-io','lz4-compact-cache-desktop-prealloc-io')
    thp_madvise=notepad_cold_profile=='lz4-compact-cache-desktop-ssd-madvise-io'
    scheduled_ssd=notepad_cold_profile=='lz4-compact-cache-desktop-ssd-qos-io'
    staged_ssd=scheduled_ssd or thp_madvise or notepad_cold_profile=='lz4-compact-cache-desktop-prepared-ssd-io'
    desktop_prepared=not (thp_madvise or scheduled_ssd) and (staged_ssd or notepad_cold_profile=='lz4-compact-cache-desktop-prepared-io')
    if staged_ssd!=(ssd_stage is not None):
        raise ValueError('The prepared SSD profile requires its verified stage')
    window_profile=window_profile or staged_ssd or desktop_prepared or notepad_cold_profile in ('lz4-compact-cache-zygote32-io','lz4-compact-cache-desktop-aot-io','lz4-compact-cache-desktop-heap32-io')
    window_settings={'window_animation_scale':'0','transition_animation_scale':'0','animator_duration_scale':'0',
                     'force_resizable_activities':'1','enable_freeform_support':'1'}
    local_media=notepad_cold_profile=='lz4-compact-cache-art-ssd-io'
    serial_tcg=notepad_cold_profile=='lz4-compact-cache-art-serial-io'
    qos = scheduled_ssd or notepad_cold_profile=='lz4-compact-cache-art-qos-io'
    inherited_art = notepad_cold_profile=='lz4-compact-cache-art-reboot-io'
    flattened = notepad_cold_profile=='lz4-compact-cache-flat-io'
    os_thread = flattened or notepad_cold_profile=='lz4-compact-cache-dual-io'
    service_properties=SERVICE_PROFILES.get('lz4-compact-cache-art-io' if inherited_art or qos or serial_tcg or local_media or prepare_window or window_profile or preallocate or stage_home or test_home or prioritize or small_reads else notepad_cold_profile,{})
    if window_profile and notepad_cold_profile in SERVICE_PROFILES:
        service_properties={**service_properties,**SERVICE_PROFILES[notepad_cold_profile]}
    if notepad_cold_profile=='lz4-compact-cache-desktop-lowram-io':
        service_properties={**service_properties,'ro.config.low_ram':'true'}
    cpu_set='1-3' if notepad_cold_profile=='lz4-compact-cache-service3cpu-io' else None
    io_thread = bool(cpu_set or service_properties) or os_thread or notepad_cold_profile in ('lz4-compact-cache-io','lz4-compact-cache1536-io')
    tuned = io_thread or notepad_cold_profile in ('compact','lz4-compact-cache','lz4-prepared-compact-cache')
    cache_mib = 2048 if io_thread or notepad_cold_profile in ('lz4-compact-cache','lz4-prepared-compact-cache') else None
    if notepad_cold_profile=='lz4-compact-cache1536-io':
        cache_mib=1536
    lz4 = bool(notepad_cold_profile and notepad_cold_profile.startswith('lz4'))
    series_name = f'a4-notepad-cold-r{cold_series}'
    qos_plugin = build/('a4-notepad-cold-r6' if scheduled_ssd else series_name)/'vcpu-qos.dylib' if qos else None
    if scheduled_ssd:
        assert desktop['sha'](qos_plugin)=='902abb34c188b112f9813842356ed0f6c864a3d41af104dbc190ea981582727c'
    if notepad_cold_profile and (app != 'notepad' or (notepad_cold_profile != 'standard' and arch != 'amd64')):
        raise ValueError('The compact Android QEMU profile requires x86-64 Notepad')
    android=app=='notepad'
    if not android and arch!='amd64': raise ValueError('7-Zip requires x86-64')
    case,=[r for r in read(signed/'verified-results.json')['tests']
           if (r['architecture'],r['app'],r['choice'])==(arch,app,'keep')]
    parent=signed/'artifacts'/arch/(Path(case['evidence']).name+'.qcow2')
    if test_home or window_profile:
        setup='lz4-compact-cache-prepare-home-io' if test_home else 'lz4-compact-cache-prepare-window-io'
        setup_series='a4-notepad-cold-r6' if cold_series>=7 else series_name
        receipt,=(build/setup_series/arch/setup).glob('boot-*/receipt.json')
        check=read(receipt)
        assert check['parent']==str(parent.resolve()) and check['root_verified_after_timing']
        if test_home:
            assert check['desktop_home']['selected']==home_component
        else:
            assert check['window_settings_after']==window_settings
        assert 'reboot: Power down' in (receipt.parent/'desktop.serial.log').read_text(errors='replace')
        parent=Path('/Volumes/Seagate')/('ZunoOS-'+setup_series)/arch/setup/(receipt.parent.name+'.qcow2')
    if desktop_prepared:
        previous_case=Path('amd64/lz4-compact-cache-desktop-io/boot-2')
        prior=build/'a4-notepad-cold-r8'/previous_case
        state=read(prior/'receipt.json')
        assert state['parent']==str(parent.resolve()) and state['root_verified_after_timing']
        assert state['window_settings_after']==window_settings
        trace=(prior/'desktop.serial.log').read_bytes()
        assert desktop['sha'](prior/'desktop.serial.log')==state['runtime']['serial_sha256']
        assert trace.index(b'ZUNO_ANDROID_ART_READY')<trace.index(b'reboot: Power down')
        parent=Path('/Volumes/Seagate/ZunoOS-a4-notepad-cold-r8')/previous_case.with_suffix('.qcow2')
    if inherited_art:
        prior=build/series_name/'amd64/lz4-compact-cache-art-io/boot-2'
        evidence=read(prior/'receipt.json')
        assert evidence['root_verified_after_timing'] and Path(evidence['parent'])==parent.resolve()
        assert evidence['profile_helper_sha256']==desktop['sha'](scripts/'set-android-qemu-art-profile.sh')
        assert 'reboot: Power down' in (prior/'desktop.serial.log').read_text(errors='replace')
        parent=Path('/Volumes/Seagate')/('ZunoOS-'+series_name)/'amd64/lz4-compact-cache-art-io/boot-2.qcow2'
    if flattened:
        flat=read(build/series_name/'flatten-verification.json')
        assert flat['source']==str(parent.resolve()) and flat['qemu_img_compare']=='identical'
        parent=Path(flat['flat'])
    prepared = notepad_cold_profile in ('prepared','lz4-prepared-compact-cache')
    if prepared:
        # This ordinary powered-off installation finished the signed background ART job.
        prior=build/'a4-app-performance-r1/amd64/notepad/boot-3'
        state=read(prior/'receipt.json')
        trace=(prior/'desktop.serial.log').read_bytes()
        assert state['parent']==str(parent.resolve()) and state['root_verified_after_timing']
        assert desktop['sha'](prior/'desktop.serial.log')==state['runtime']['serial_sha256']
        assert 0<trace.index(b'ZUNO_ANDROID_ART_READY')<trace.index(b'reboot: Power down')
        parent=assets/'amd64/notepad/boot-3.qcow2'
    if notepad_cold_profile:
        artifacts=build/series_name
        if trace_services:
            assert arch=='amd64' and cold_series==11 and notepad_cold_profile=='lz4-compact-cache-desktop-io'
            artifacts=artifacts/'service-trace'
        folder=artifacts/arch/notepad_cold_profile
        diskdir=Path('/Volumes/Seagate')/('ZunoOS-'+series_name)/arch/notepad_cold_profile
    else:
        folder=out/arch/app
        diskdir=assets/arch/app
    folder.mkdir(parents=True,exist_ok=True)
    evidence=folder/f'boot-{trial}'
    diskdir.mkdir(parents=True,exist_ok=True)
    overlay=diskdir/(evidence.name+'.qcow2')
    if evidence.exists() or overlay.exists(): raise FileExistsError(evidence)
    root=signed/arch/'root.squashfs'
    proof=read(signed/'signed-bundle-verification.json')['architectures'][arch]
    sha=desktop['sha']
    assert all(case[k]==v for k,v in proof.items()) and case['slot']=='B' and case['version']=='1.3.10'
    assert sha(root)==case['root_sha256'] and sha(signed/'public-signatures'/(arch+'-update.cms'))==proof['cms_sha256']
    if android:
        pack=build/'android-systemui-after-rollback-r1/patched-r2'/arch/'android.squashfs'
        if lz4:
            pack=build/'android-cold-launch-r8/amd64/cold-r17/android.squashfs'
            expected='bc2d671778b95de96410bdb89cc7111d09099816731aeec8f6706d3b39fb2866'
            assert sha(pack)==expected
        profile='zuno-droidprofile'
    else:
        pack=build/'desktop-app-integration-r1/r11/amd64/windows.squashfs'
        profile='zuno-winprofile'
    record=dict(architecture=arch,app=app,slot='B',version='1.3.10',root_sha256=case['root_sha256'],
                cms_sha256=proof['cms_sha256'],parent=str(parent.resolve(strict=True)),runtime_pack=str(pack),
                host_cache='uncontrolled',measurements={})
    reference=case['note'] if android else 'welcome.txt'
    def exercise(when,q,log,action,wait,login,capture,send,type_text):
        cmd=qa['serial_command'](log,send,q.process)
        def click(x,y):
            move(q,0,0); time.sleep(.18); q.click(x,y)
        if when=='greeter':
            wait('root@zunoos:/#')
            action('A4_BENCH_READY',lambda:send("stty -echo; echo A4_BENCH_''READY"))
            assert cmd('cat /usr/lib/zunoos/system-version')=='1.3.10'
            assert 'rauc.slot=B' in cmd('cat /proc/cmdline').split()
            record['boot_id']=cmd('cat /proc/sys/kernel/random/boot_id')
            return
        def apps():
            old=log.count(b'ZUNO_M105 SNAPSHOT valid=1 status_request=1')
            click(613,719)
            wait('ZUNO_M105 SNAPSHOT valid=1 status_request=1',old+1,timeout=60)
        def wine_pid():
            return cmd("for f in /proc/[0-9]*/comm; do read n < \"$f\" 2>/dev/null && test \"$n\" = 7zFM.exe && grep -q winewayland.drv \"${f%/comm}/maps\" && echo \"${f%/comm}\" && break; done; true")
        def android_pid():
            return cmd('pidof com.farmerbb.notepad || true')
        apps()
        cold_check=('! systemctl is-active --quiet zuno-android-settings && ! pidof system_server && ! pidof com.farmerbb.notepad'
                    if android else '! systemctl is-active --quiet zuno-windows@launch && ! pgrep -u zuno-windows')
        cmd(cold_check)
        if cpu_set:
            cmd('systemctl set-property --runtime zuno-android-settings.service AllowedCPUs='+cpu_set)
        helpers={'lz4-compact-cache-art-io':'set-android-qemu-art-profile.sh',
                 'lz4-compact-cache-lowram-io':'set-android-qemu-lowram.sh'}
        if (qos and not scheduled_ssd) or serial_tcg or local_media or preallocate or prioritize or small_reads:
            helpers[notepad_cold_profile]='set-android-qemu-art-profile.sh'
        if notepad_cold_profile in helpers:
            helper=scripts/helpers[notepad_cold_profile]
            encoded=base64.b64encode(helper.read_bytes()).decode()
            cmd(': > /run/zuno-profile.b64')
            for start in range(0,len(encoded),1200):
                cmd('printf %s '+encoded[start:start+1200]+' >> /run/zuno-profile.b64')
            cmd('base64 -d /run/zuno-profile.b64 > /run/zuno-profile.sh')
            assert cmd('sha256sum /run/zuno-profile.sh').split()[0]==sha(helper)
            cmd('sh /run/zuno-profile.sh enable')
            if notepad_cold_profile=='lz4-compact-cache-art-io':
                cmd('sh /run/zuno-profile.sh default')
                cmd("! grep -Eq '^dalvik.vm.(jitthreshold|heapstartsize)[ =]' /state/zuno-android/waydroid_base.prop")
                cmd('sh /run/zuno-profile.sh enable')
                record['profile_default_restore_checked']=True
            record['profile_helper_sha256']=sha(helper)
        elif service_properties and not inherited_art:
            apply_service_properties(cmd,service_properties)
        if small_reads:
            # Adjust only the asynchronous read windows. The signed unit still opens its usual dm-verity mapping.
            dev='/dev/disk/by-id/virtio-zuno-droidprofile'
            record['original_runtime_readahead_sectors']=int(cmd('blockdev --getra '+dev))
            cmd('blockdev --setra 64 '+dev)
            unit='[Service]\nExecStartPost=/bin/sh -ec \'dev=$(findmnt -nro SOURCE /run/zuno-android-pack); blockdev --setra 64 "$dev"\'\n'
            directory='/run/systemd/system/zuno-android-pack.service.d'
            cmd('mkdir -p '+directory+' && printf %s '+base64.b64encode(unit.encode()).decode()+
                ' | base64 -d > '+directory+'/readahead.conf && systemctl daemon-reload')
        if prioritize:
            helper=scripts/'qemu-android-boot-priority.py'
            encoded=base64.b64encode(helper.read_bytes()).decode()
            cmd(': > /run/zuno-boot-priority.b64')
            for start in range(0,len(encoded),1200):
                cmd('printf %s '+encoded[start:start+1200]+' >> /run/zuno-boot-priority.b64')
            cmd('base64 -d /run/zuno-boot-priority.b64 > /run/zuno-boot-priority.py')
            assert cmd('sha256sum /run/zuno-boot-priority.py').split()[0]==sha(helper)
            record['guest_priority_helper_sha256']=sha(helper)
            unit='[Unit]\nDescription=Android startup scheduling trial\nAfter=zuno-android-pack.service\n[Service]\nType=oneshot\nExtensionDirectories=/run/zuno-android-pack\nStandardError=journal+console\nExecStart=/usr/bin/python3 /run/zuno-boot-priority.py\n'
            drop='[Unit]\nWants=zuno-boot-priority.service\n'
            cmd('mkdir -p /run/systemd/system/zuno-android-settings.service.d')
            for path,body in [('zuno-boot-priority.service',unit),('zuno-android-settings.service.d/priority.conf',drop)]:
                cmd('printf %s '+base64.b64encode(body.encode()).decode()+' | base64 -d > /run/systemd/system/'+path)
            cmd('systemctl daemon-reload')
        if prepared or desktop_prepared:
            cmd('read -r id < /usr/lib/zunoos/android-art-id && test -f "/state/zuno-apk-registry/art-$id"')
            record['art_prepared_before_boot']=True
        if thp_madvise:
            thp='/sys/kernel/mm/transparent_hugepage/enabled'
            record['thp_original']=cmd('cat '+thp)
            assert '[always]' in record['thp_original']
            cmd('echo madvise > '+thp)
            record['thp_applied']=cmd('cat '+thp)
            assert '[madvise]' in record['thp_applied']
            counters="grep -E '^(thp_fault_alloc|thp_fault_fallback|thp_split_pmd|compact_stall|pgmajfault) ' /proc/vmstat"
            record['guest_vm_before']=cmd(counters)
        record['desktop_idle']=idle(cmd)
        cmd(cold_check)
        cold_pid=None
        if notepad_cold_profile:
            flags=set(cmd("sed -n 's/^flags[[:space:]]*: //p' /proc/cpuinfo | head -1").split())
            if arch=='amd64':
                assert 'sse4_2' in flags
                if tuned: assert flags.isdisjoint({'la57','erms','fsrm'})
            record['guest_cpu_flags']=sorted(flags)
            record['qemu_profile']=notepad_cold_profile
        for label in (('cold',) if notepad_cold_profile else ('cold','repeat')):
            with tempfile.TemporaryDirectory() as temporary:
                frame=Path(temporary)/'frame.ppm'
                def scan():
                    q.execute('screendump',{'filename':str(frame)})
                    with Image.open(frame) as src:
                        return src.convert('RGB')
                assert not recognize(scan(),android,reference)
                x,y=(735,415) if android else (248,208)
                move(q,0,0); time.sleep(.18); move(q,x,y); time.sleep(.18)
                if cold_series>=6:
                    record['before_click']=startup_counters(q)
                if cold_series>=7:
                    from qemu_cold_host_sample import sample
                    def sample_host(elapsed):
                        row=sample(q.process.pid,elapsed)
                        if load_sample is not None:
                            row.update(load_sample())
                        return row
                    samples=[sample_host(0)]
                start=time.monotonic()
                for down in [True,False]:
                    q.execute('input-send-event',{'events':[{'type':'btn','data':{'button':'left','down':down}}]})
                    if down: time.sleep(.06)
                previous=0.0
                deadline=start+(600 if android else 90)
                while True:
                    im=scan()
                    seen=time.monotonic()-start
                    text=recognize(im,android,reference)
                    if text:
                        im.save(evidence/(label+'-ready.png')); break
                    if cold_series>=7 and seen-samples[-1]['elapsed_s']>=5:
                        samples.append(sample_host(seen))
                    if int(seen)//30 != int(previous)//30:
                        im.save(evidence/(label+'-progress.png'))
                    if cold_series>=7 and seen>180:
                        (evidence/'host-samples.json').write_text(json.dumps(samples))
                        im.save(evidence/(label+'-timeout.png')); raise TimeoutError('180 s cold launch diagnostic limit')
                    if time.monotonic()>deadline:
                        im.save(evidence/(label+'-timeout.png')); raise TimeoutError(label+' visible data row')
                    previous=seen
                    time.sleep(.35)
            if cold_series>=7:
                samples.append(sample_host(seen))
                (evidence/'host-samples.json').write_text(json.dumps(samples,indent=2)+'\n')
            if cold_series>=6:
                record['after_visible']=startup_counters(q)
            print(arch,app,label,'visible',round(seen,3),flush=True)
            if android:
                wait('ZUNO_APK_LAUNCHED',1 if label=='cold' else 2,timeout=200)
                pid=android_pid()
            else:
                pid=wine_pid()
            assert pid and pid!=cold_pid
            if notepad_cold_profile:
                record['measurements'][label]=dict(click_to_visible_s=round(seen,3),
                    preceding_negative_s=round(previous,3),ocr=text,app_pid=pid)
                if cold_series>1:
                    cpu_count=len(q.execute('query-cpus-fast'))
                    guest_bytes=q.execute('query-memory-size-summary')['base-memory']
                    assert (cpu_count,guest_bytes//1048576)==((4,4096) if arch=='amd64' else (2,3072))
                    record['qmp_guest_resources']=dict(vcpus=cpu_count,ram_bytes=guest_bytes)
                    if preallocate:
                        assert q.execute('qom-get',{'path':'/objects/guestmem','property':'prealloc'})
                        record['qemu_preallocated_bytes']=q.execute('qom-get',{'path':'/objects/guestmem','property':'size'})
                        assert record['qemu_preallocated_bytes']==guest_bytes
                    if serial_tcg:
                        worker_ids={entry['thread-id'] for entry in q.execute('query-cpus-fast')}
                        assert len(worker_ids)==1
                        record['tcg_threading']='single'
                    if io_thread:
                        io,=[x for x in q.execute('query-iothreads') if x['id']=='android-io']
                        assert io['thread-id']>0 and io['poll-max-ns']==0
                        record['android_io_thread']=io
                        if os_thread:
                            worker,=[x for x in q.execute('query-iothreads') if x['id']=='os-io']
                            assert worker['poll-max-ns']==0
                            owners={}
                            disks=q.execute('query-block')
                            for drive,thread in [('zuno-os','os-io'),('zuno-droidprofile','android-io')]:
                                disk,=[d for d in disks if d.get('device')==drive]
                                owner=q.execute('qom-get',{'path':disk['qdev'].rsplit('/virtio-backend',1)[0],
                                                           'property':'iothread'})
                                assert owner=='/objects/'+thread,(drive,owner)
                                owners[drive]=owner
                            record['block_device_owners']=owners
                            record['os_io_thread']=worker
                    record['host_tcg_cache_mib_requested']=cache_mib
                    record['cpu_model']=desktop['COMPACT_X86_CPU'] if tuned else ('host' if arch=='arm64' else 'max')
                    if arch=='amd64':
                        jit=q.execute('human-monitor-command',{'command-line':'info jit'})
                        (evidence/'tcg-at-window.txt').write_text(jit+'\n')
                service_pid=int(cmd('systemctl show -p MainPID --value zuno-android-settings'))
                assert service_pid>1
                def android_cmd(command,**opts):
                    prefix=f'a() {{ nsenter -t {service_pid} -m -n -- lxc-attach -P /var/lib/waydroid/lxc -n waydroid -- /system/bin/env PATH=/system/bin:/system/xbin "$@"; }}; '
                    return cmd(prefix+command,**opts)
                if thp_madvise: record['guest_vm_after']=cmd(counters)
                if cold_series>=5 and arch=='amd64':
                    record['guest_clocksource']=cmd('cat /sys/devices/system/clocksource/clocksource0/current_clocksource /sys/devices/system/clocksource/clocksource0/available_clocksource')
                    if cpu_set:
                        actual=cmd("p=$(pidof system_server); awk '/^Cpus_allowed_list:/{print $2}' /proc/$p/status")
                        assert actual==cpu_set,actual
                        record['android_service_cpus']=actual
                    values={key:android_cmd('a getprop '+key) for key in dict.fromkeys(('ro.config.avoid_gfx_accel','ro.config.low_ram','ro.zygote','dalvik.vm.heapstartsize','dalvik.vm.jitthreshold',*service_properties))}
                    record['android_service_properties']=values
                    record['android_zygote_configs']=android_cmd("a sh -c 'ls /system/etc/init/hw/init.zygote*.rc; getprop ro.product.cpu.abilist'")
                    if service_properties:
                        paths="/var/lib/waydroid/waydroid.cfg /var/lib/waydroid/waydroid_base.prop /var/lib/waydroid/waydroid.prop /run/zuno-android/base.prop"
                        inspect=f"for f in {paths}; do echo $f; grep -E 'low_ram|avoid_gfx|zygote.disable_gl' $f; done; grep -nE 'prop|init -f' /usr/lib/zunoos/start-android-settings"
                        probe=cmd('p=$(systemctl show -p MainPID --value zuno-android-settings); nsenter -t $p -m -- sh -c '+shlex.quote(inspect),check=False)
                        (evidence/'property-readback.txt').write_text(str(values)+'\n'+probe+'\n')
                    assert all(values[k]==v for k,v in service_properties.items()),values
                    events=android_cmd("a logcat -d -b events -v monotonic -s boot_progress_start:I boot_progress_preload_start:I boot_progress_preload_end:I boot_progress_system_run:I boot_progress_pms_ready:I boot_progress_ams_ready:I wm_boot_animation_done:I am_user_state_changed:I | tail -35",check=False)
                    (evidence/'android-boot-events.txt').write_text(events+'\n')
                    if trace_services:
                        def event_time(name):
                            return float(re.search(r'^\s*([\d.]+).*?I '+name+':',events,re.M)[1])
                        # Keep nontrivial spans overlapping PMS-ready to AMS-ready, including those that end later.
                        lower=event_time('boot_progress_pms_ready')
                        upper=event_time('boot_progress_ams_ready')
                        selection=f"/took to complete:/ && $NF+0 >= 10 && $1+0 >= {lower} && $1-$NF/1000 <= {upper}"
                        timers="a logcat -b all -d -v monotonic -s SystemServerTiming:V SystemServerTimingAsync:V"
                        timings=android_cmd(timers+" | awk "+shlex.quote(selection))
                        (evidence/'system-server-timings.txt').write_text(timings+'\n')
                if cold_series>=6 and arch=='amd64':
                    events=android_cmd("a logcat -b all -d -v monotonic | grep -Ei 'boot is finished|long monitor contention|Timed out waiting for|StartServices took|preload.*classes|waiting for .* draw|Screen enabled after' | tail -55",check=False)
                    (evidence/'android-startup-diagnostics.txt').write_text(events+'\n')
                if cold_series>=7 and arch=='amd64':
                    diagnostics=[
                        'a cat /proc/1/cgroup',
                        "a logcat -b all -d | grep -E '(concurrent copying GC freed|WaitForGcToComplete blocked)' | tail -35",
                        "a dumpsys meminfo system_server | grep -E 'TOTAL PSS|TOTAL RSS|Dalvik Heap' | head -5",
                        "a dumpsys package dexopt | grep -A3 -F '[com.farmerbb.notepad]' | head -4",
                        "a cat /proc/self/mountinfo | grep -E 'cgroup|cpuset' | tail -25",
                        'a cat /proc/cgroups',
                        'a cat /sys/fs/cgroup/cgroup.controllers /sys/fs/cgroup/cgroup.subtree_control',
                        'a ls -ld /dev/cpuset /dev/cpuctl /dev/blkio /sys/fs/cgroup/uid_1000',
                        "a cat /etc/cgroups.json /vendor/etc/cgroups.json | head -160",
                        "a logcat -b all -d -s libprocessgroup:W | head -35",
                        "cat /sys/kernel/mm/transparent_hugepage/enabled; systemctl show -p ControlGroup -p AllowedCPUs -p CPUWeight zuno-android-settings",
                    ]
                    if thp_madvise:
                        diagnostics+=["a logcat -b events -d -s am_proc_start:I | head -60",
                                      "a dumpsys cpuinfo | head -45",
                                      "a logcat -b all -d -s art:W dex2oat:W | head -45",
                                      "a dumpsys package dexopt | grep -E '(^  \\[|status=)' | head -650",
                                      "grep -E 'AnonHugePages|PageTables|Cached|MemAvailable' /proc/meminfo"]
                    probes=[test+'\n'+android_cmd(test,check=False) for test in diagnostics]
                    (evidence/'android-cgroups.txt').write_text('\n\n'.join(probes)+'\n')
                if lz4:
                    device=cmd('findmnt -nro SOURCE /run/zuno-android-pack')
                    if small_reads:
                        windows=cmd('blockdev --getra /dev/disk/by-id/virtio-zuno-droidprofile; blockdev --getra '+shlex.quote(device))
                        assert windows.split()==['64','64'],windows
                        record['runtime_readahead_kib']=[32,32]
                    name=cmd('dmsetup info -c --noheadings -o name '+shlex.quote(device)).strip()
                    assert re.fullmatch(r'zuno-pack-\d+',name)
                    table=cmd('dmsetup table '+name).split()
                    state=cmd('dmsetup status '+name)
                    backing=cmd('p=$(readlink -f /dev/disk/by-id/virtio-zuno-droidprofile); cat "/sys/class/block/${p##*/}/dev"')
                    meta=cmd('cat /usr/lib/zunoos/android-pack-'+str(pack.stat().st_size)+'.verity').split()
                    assert table[2:6]==['verity','1',backing,backing] and table[11]==meta[3]
                    assert table[11]=='4f896e2de94f7c36beb7a153942b401e56bf570398f5cd4907ad71799288d6a3'
                    assert re.search(r'\bverity V\b',state)
                    record['active_pack']=dict(table=table,status=state,signed_pin=meta,bytes=pack.stat().st_size)
                def check_desktop_profile():
                    if cold_series==11 and arch=='amd64':
                        # The note has been opened. Sample memory before collecting additional diagnostics.
                        snapshot=cmd("awk '/^(MemTotal|MemAvailable):/{print $2}' /proc/meminfo; "
                                     "for name in system_server com.farmerbb.notepad; do "
                                     "p=$(pidof $name) || exit 1; awk '/^Pss:/{print $2}' /proc/$p/smaps_rollup; done")
                        total,available,system_pss,note_pss=map(int,snapshot.split())
                        assert 0 < available < total and 0 < min(system_pss,note_pss)
                        record['editor_memory_kib']=dict(guest_used=total-available,system_server_pss=system_pss,notepad_pss=note_pss)
                        if not trace_services:
                            timings=android_cmd("a logcat -b all -d -v monotonic -s SystemServerTiming:V SystemServerTimingAsync:V | grep -F 'took to complete:' | tail -180")
                            (evidence/'system-server-timings.txt').write_text(timings+'\n')
                    if prioritize:
                        status=cmd('systemctl status zuno-boot-priority --no-pager --full',check=False)
                        (evidence/'guest-priority-service.txt').write_text(status+'\n')
                        observed=json.loads(cmd('for i in 1 2 3 4 5; do test -s /run/zuno-boot-priority.json && break; sleep 1; done; cat /run/zuno-boot-priority.json'))
                        assert observed['restored_live_threads']>0 and 'system_server' in observed['changed_threads']
                        record['guest_startup_priority']=observed
                    if stage_home or test_home:
                        apk=build/series_name/'desktop-home-test.apk'
                        resolve='a cmd package resolve-activity --brief --user 0 -a android.intent.action.MAIN -c android.intent.category.HOME'
                        def selected():
                            return android_cmd(resolve).splitlines()[-1]
                        if stage_home:
                            original=selected()
                            assert 'com.android.launcher3/' in original,original
                            blob=base64.b64encode(apk.read_bytes()).decode()
                            cmd(': > /run/zuno-home.b64')
                            for pos in range(0,len(blob),1200):
                                cmd('printf %s '+blob[pos:pos+1200]+' >> /run/zuno-home.b64')
                            cmd('base64 -d /run/zuno-home.b64 > /run/zuno-home.apk')
                            android_cmd("a sh -c 'cat > /data/local/tmp/zuno-home.apk' < /run/zuno-home.apk")
                            assert android_cmd('a sha256sum /data/local/tmp/zuno-home.apk').split()[0]==sha(apk)
                            assert 'Success' in android_cmd('a pm install /data/local/tmp/zuno-home.apk')
                            android_cmd('a rm /data/local/tmp/zuno-home.apk')
                            android_cmd('a cmd package set-home-activity --user 0 '+home_component)
                            record['original_home']=original
                            cmd('sleep 3; sync')
                        chosen=selected()
                        assert chosen==home_component,chosen
                        original=android_cmd(resolve+' -p com.android.launcher3').splitlines()[-1]
                        assert original.startswith('com.android.launcher3/'),original
                        installed=android_cmd('a pm path '+home_package).split('package:')[-1].strip()
                        assert installed.startswith('/data/app/') and android_cmd('a sha256sum '+shlex.quote(installed)).split()[0]==sha(apk)
                        record['desktop_home']=dict(selected=chosen,original_available=original,apk_sha256=sha(apk))
                    if prepare_window or window_profile:
                        def settings():
                            return {key:android_cmd('a settings get global '+key) for key in window_settings}
                        if prepare_window:
                            record['window_settings_before']=settings()
                            for key,value in window_settings.items():
                                android_cmd(f'a settings put global {key} {value}')
                            cmd('sleep 3; sync')
                        actual=settings()
                        assert actual==window_settings,actual
                        record['window_settings_after']=actual
                record['reopened']=apk_note_lifecycle.run(arch,evidence,android_cmd,capture,
                    phase='read',expected_note=reference,launched_from_desktop=True,after_read=check_desktop_profile)
                if cold_series>=5 and arch=='amd64':
                    field='after_android_stop_guest_available_kib' if cold_series>=6 else 'post_open_guest_available_kib'
                    record[field]=int(cmd("awk '/^MemAvailable:/{print $2}' /proc/meminfo"))
                assert cmd(f'head -c {root.stat().st_size} /dev/vda5 | sha256sum',timeout=500).split()[0]==case['root_sha256']
                record['root_verified_after_timing']=True
                return
            obs=dict(click_to_visible_s=round(seen,3),preceding_negative_s=round(previous,3),
                     ocr=text,app_pid=pid,idle=idle(cmd))
            record['measurements'][label]=obs
            if label=='cold':
                cold_pid=pid
                if android:
                    container=cmd('systemctl show -p MainPID --value zuno-android-settings')
                    shell=f'nsenter -t {int(container)} -m -n -- lxc-attach -P /var/lib/waydroid/lxc -n waydroid -- /system/bin/env PATH=/system/bin:/system/xbin'
                    cmd(shell+' am force-stop com.farmerbb.notepad')
                    cmd('for i in $(seq 1 50); do pidof com.farmerbb.notepad >/dev/null || exit 0; sleep 0.3; done; exit 1')
                    assert cmd('systemctl show -p MainPID --value zuno-android-settings')==container and int(container)>1
                    record['repeat_runtime']='Android service retained; app process stopped'
                else:
                    chord(q,'alt','f4')
                    cmd('for i in $(seq 1 50); do systemctl is-active --quiet zuno-windows@launch || exit 0; sleep 0.3; done; exit 1')
                    assert not wine_pid()
                    record['repeat_runtime']='File Manager exited; same guest boot and Wine prefix'
                # Click the shell dock from the exposed desktop and wait for the app list.
                apps()
            else:
                # Time repeats at the same point in the protocol on every boot. If
                # background jobs are still busy, continue measuring idle RAM separately.
                observations=[record['measurements'][k]['idle'] for k in ('cold','repeat')]
                if all(d['busy_pct']>10 for d in observations):
                    record['settling']=[]
                    for window in range(12):
                        latest=idle(cmd)
                        record['settling'].append(latest)
                        print(arch,app,'settling',window+1,round(latest['busy_pct'],1),flush=True)
                        if latest['busy_pct']<=10: break
                        detail=cmd('ps -eo comm,pcpu --sort=-pcpu | head -12; systemctl show -p ActiveState -p SubState zuno-android-optimize.service',check=False)
                        (evidence/'background-jobs.txt').write_text(detail+'\n')
                # Validate the running root after timing to avoid warming its pages beforehand.
                assert cmd(f'head -c {root.stat().st_size} /dev/vda5 | sha256sum',timeout=500).split()[0]==case['root_sha256']
                record['root_verified_after_timing']=True
                cmd('sync')
    with ExitStack() as stack:
        guest_parent,guest_overlay,guest_pack=parent,overlay,pack
        if staged_ssd:
            stage_tag='qos' if scheduled_ssd else 'madvise' if thp_madvise else 'ssd'
            stage_file=build/series_name/f'{stage_tag}-stage.json'
            stage=read(stage_file)
            assert stage['source']==str(parent.resolve()) and stage['qemu_img_compare']=='identical'
            guest_parent=ssd_stage/'signed-slot-b.qcow2'
            guest_pack=ssd_stage/'android.squashfs'
            guest_overlay=ssd_stage/f'boot-{trial}.qcow2'
            assert stage['pack_sha256']==expected and stage['directory']==str(ssd_stage)
            record['ssd_stage_proof_sha256']=sha(stage_file)
        if local_media:
            temp=Path(stack.enter_context(tempfile.TemporaryDirectory(prefix='zuno-ssd-',dir='/private/tmp')))
            flat=read(build/'a4-notepad-cold-r4/flatten-verification.json')
            assert flat['source']==str(parent.resolve()) and flat['qemu_img_compare']=='identical'
            guest_parent=temp/'signed-slot-b.qcow2'
            guest_pack=temp/'android.squashfs'
            guest_overlay=temp/'trial.qcow2'
            shutil.copyfile(flat['flat'],guest_parent)
            guest_parent.chmod(0o600)
            shutil.copyfile(pack,guest_pack)
            assert sha(guest_pack)==expected
            subprocess.run(['qemu-img','compare','-q','-f','qcow2','-F','qcow2',str(guest_parent),str(parent)],check=True)
            record['temporary_ssd_media']=dict(logical_disk_matches_parent=True,pack_sha256=expected,
                                               flattened_source=flat['flat'],writable_layer='temporary internal SSD')
        desktop['run'](arch,guest_parent,guest_overlay,evidence,image_format='qcow2',expected_slot='B',authorization=exercise,
                       shutdown_via_console=True,profile_disks=[(guest_pack,profile,True)],
                       memory_mib=(4096 if arch=='amd64' else 3072) if android else 1536,
                       vcpus=4 if android and arch=='amd64' else 2,compact_x86_cpu=tuned,tcg_cache_mib=cache_mib,android_io_thread=io_thread,os_io_thread=os_thread,
                       vcpu_qos_plugin=qos_plugin,serial_tcg=serial_tcg,preallocate_ram=preallocate)
    if qos:
        workers=re.findall(r'ZUNO_VCPU_QOS cpu=(\d+) thread=(\d+) before=(\d+) after=(\d+) rc=(\d+)',(evidence/'qemu.stderr.log').read_text())
        assert len(workers)==4 and {w[0] for w in workers}==set('0123') and len({w[1] for w in workers})==4
        assert all(w[3:] == ('25','0') for w in workers)
        record['qos_workers']=workers
        record['qos_plugin_sha256']=sha(qos_plugin)
    record['runtime']=read(evidence/'runtime.json')
    (evidence/'receipt.json').write_text(json.dumps(record,indent=2)+'\n')
    print('A4_APP_PERFORMANCE_PASS',arch,app,trial,flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('arch',choices=('amd64','arm64'))
    p.add_argument('app',choices=('7zip','notepad'))
    p.add_argument('trial',type=int)
    p.add_argument('--notepad-cold-profile',choices=('standard','compact','prepared','lz4','lz4-compact-cache','lz4-prepared-compact-cache','lz4-compact-cache-io','lz4-compact-cache-dual-io','lz4-compact-cache-flat-io','lz4-compact-cache1536-io','lz4-compact-cache-service3cpu-io','lz4-compact-cache-art-reboot-io','lz4-compact-cache-art-qos-io','lz4-compact-cache-art-serial-io','lz4-compact-cache-art-ssd-io','lz4-compact-cache-art-prealloc-io','lz4-compact-cache-prepare-window-io','lz4-compact-cache-desktop-io','lz4-compact-cache-desktop-lowram-io','lz4-compact-cache-prepare-home-io','lz4-compact-cache-home-io','lz4-compact-cache-art-priority-io','lz4-compact-cache-art-readahead32-io','lz4-compact-cache-desktop-prealloc-io','lz4-compact-cache-desktop-prepared-io',*SERVICE_PROFILES),
                   help='Measure the signed guest cold launch and reopen the original note in the editor')
    p.add_argument('--cold-series',type=int,choices=(1,2,3,4,5,6,7,8,9),default=1)
    args=p.parse_args()
    destination=build/f'a4-notepad-cold-r{args.cold_series}' if args.notepad_cold_profile else out
    destination.mkdir(exist_ok=True)
    with (destination/'.benchmark.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        run(**vars(args))
