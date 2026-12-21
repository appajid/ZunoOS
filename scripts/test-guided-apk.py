"""Install the selected APK through Files, then check its note through the desktop icon on a new boot."""
import argparse
import json
from pathlib import Path
import re
import shlex
import runpy
import subprocess
import tempfile
import threading
import time

from PIL import Image,ImageChops

import apk_note_lifecycle as notes
from test_desktop import chord

ROOT = Path(__file__).resolve().parents[1]
BUILD = (ROOT/'build').resolve()
QA = runpy.run_path(str(ROOT/'scripts/test-third-party-apk.py'))
DESKTOP = QA['DESKTOP']
MEDIA = BUILD/'desktop-app-integration-r1/third-party-apk-r1/media'
FILE = '/state/zuno-user/'+QA['APK']
REGISTRY = '/state/zuno-apk-registry/notepad'


def run(arch, label, phase, parent, candidate, benchmark=False, series=1, vcpus=None, trace_window_boot=False, tcg_cache_mib=None, prepare_art=False, prepared_state=False, control_state=False, compact_x86_cpu=False, narrow_x86_vectors=False):
    out = BUILD/'guided-apk-r1'/arch
    installed = out
    if benchmark:
        if phase != 'reboot': raise ValueError('A cold comparison requires a saved installation')
        out = BUILD/f'android-cold-launch-r{series}'/arch
        out.mkdir(parents=True, exist_ok=True)
    sources = {'cold-r2': BUILD/'android-cold-launch-r1'/arch, 'cold-r3': BUILD/'android-cold-launch-r2'/arch, 'cold-r4': BUILD/'android-cold-launch-r2'/arch, 'cold-r5': BUILD/'android-cold-launch-r2'/arch, 'cold-r6': BUILD/'android-cold-launch-r3'/arch, 'cold-r7': BUILD/'android-cold-launch-r3'/arch, 'cold-r8': BUILD/'android-cold-launch-r4'/arch, 'cold-r9': BUILD/'android-cold-launch-r4'/arch, 'cold-r10': BUILD/'android-cold-launch-r5'/arch, 'cold-r11': BUILD/'android-cold-launch-r5'/arch, 'cold-r12': BUILD/'android-cold-launch-r6'/arch,'cold-r13': BUILD/'android-cold-launch-r6'/arch,'cold-r14': BUILD/'android-cold-launch-r7'/arch,'cold-r15': BUILD/'android-cold-launch-r7'/arch,'cold-r16': BUILD/'android-cold-launch-r8'/arch,'cold-r17': BUILD/'android-cold-launch-r8'/arch,'cold-r18': BUILD/'android-cold-launch-r9'/arch,'cold-r19': BUILD/'android-cold-launch-r10'/arch}
    root = sources.get(candidate, installed)/candidate/'root.squashfs'
    evidence = out/label
    overlay = out/(label+'.qcow2')
    install = phase == 'install'
    original = BUILD/'notepad-ab-persistence-r1'/arch/'baseline.raw'
    pack = BUILD/'android-systemui-after-rollback-r1/patched-r2'/arch/'android.squashfs'
    if candidate in ('cold-r4','cold-r5','cold-r6','cold-r7','cold-r8','cold-r9','cold-r10','cold-r11','cold-r12','cold-r13','cold-r14','cold-r15','cold-r16','cold-r17','cold-r18','cold-r19'):
        pack = (sources['cold-r7']/'cold-r7' if candidate=='cold-r8' else root.parent)/'android.squashfs'
    if candidate in ('cold-r11','cold-r12','cold-r13','cold-r14','cold-r15','cold-r16'):
        pack = sources['cold-r9']/'cold-r9/android.squashfs'
    if (prepare_art or prepared_state) and (not benchmark or arch != 'amd64' or candidate not in ('cold-r11','cold-r12','cold-r13','cold-r14','cold-r15','cold-r16','cold-r17','cold-r18','cold-r19') or (prepare_art and prepared_state)):
        raise ValueError('ART preparation and verification require separate x86-64 engineering boots')
    if candidate == 'cold-r18':
        pack = sources['cold-r17'] / 'cold-r17/android.squashfs'
    profile_disk = (pack,'zuno-droidprofile',True)
    if candidate == 'cold-r10':
        profile_disk = (root.parent/'android.qcow2','zuno-droidprofile',True,'qcow2')
    if evidence.exists() or overlay.exists():
        raise FileExistsError(label)
    if install:
        base = out/(label+'-slot.qcow2')
        if base.exists(): raise FileExistsError(base)
        subprocess.run(['qemu-img','create','-q','-f','qcow2','-F','raw','-b',original,base],check=True)
        base.chmod(0o600)
        with tempfile.TemporaryDirectory() as tmp:
            runpy.run_path(str(ROOT/'scripts/run-rc2-version.py'))['write_root_slot'](original,root,base,Path(tmp),'A')
    else:
        base = (installed/(parent+'.qcow2')).resolve(strict=True)
        first = json.loads((installed/parent/'pass.json').read_text())
    if control_state:
        if not benchmark or arch != 'amd64' or candidate != 'cold-r9':
            raise ValueError('The extra-boot control uses the original x86-64 runtime')
        control = json.loads((out/'control-1/pass.json').read_text())
        assert control['state_uuid'] == first['state_uuid'] and control['notepad']['note'] == first['notepad']['note']
        base = (out/'control-1.qcow2').resolve(strict=True)
    if prepared_state or (prepare_art and candidate in ('cold-r13','cold-r16')):
        prepared_dir = BUILD/'android-cold-launch-r6'/arch if prepared_state and candidate in ('cold-r13','cold-r14','cold-r15','cold-r16','cold-r17','cold-r18','cold-r19') else BUILD/'android-cold-launch-r5'/arch
        if candidate == 'cold-r16':
            prepared_dir = out if prepared_state else BUILD/'android-cold-launch-r6'/arch
        seeded = json.loads((prepared_dir/'art-prepare/pass.json').read_text())
        assert seeded['art_prepared'] and seeded['state_uuid'] == first['state_uuid']
        assert seeded['notepad']['note'] == first['notepad']['note']
        base = (prepared_dir/'art-prepare.qcow2').resolve(strict=True)
    if benchmark:
        trial_base = out/(label+'-slot.qcow2')
        if trial_base.exists(): raise FileExistsError(trial_base)
        trial_base.touch(mode=0o600, exist_ok=False)
        subprocess.run(['qemu-img','create','-q','-f','qcow2','-F','qcow2','-b',base,trial_base],check=True)
        trial_base.chmod(0o600)
        with tempfile.TemporaryDirectory() as tmp:
            runpy.run_path(str(ROOT/'scripts/run-rc2-version.py'))['write_root_slot'](original,root,trial_base,Path(tmp),'A')
        base = trial_base
    assert DESKTOP['sha'](MEDIA/QA['APK']) == notes.HASH
    receipt = dict(candidate=candidate,architecture=arch,phase=phase,root_sha256=DESKTOP['sha'](root))
    def exercise(when,q,log,action,wait,login,capture,send,type_text):
        cmd = QA['serial_command'](log,send,q.process)
        if when == 'greeter':
            wait('root@zunoos:/#')
            action('APK_TEST_READY',lambda:send("stty -echo; echo APK_TEST_''READY"))
            assert cmd(f'head -c {root.stat().st_size} /dev/vda4 | sha256sum',timeout=420).split()[0]==receipt['root_sha256']
            if compact_x86_cpu:
                flags = set(cmd("sed -n '/^flags/{p;q;}' /proc/cpuinfo").split())
                assert {'lm','aes','sha_ni','sse4_2','popcnt'} <= flags and not flags.intersection({'la57','erms','fsrm'})
                model = DESKTOP['COMPACT_X86_CPU']
                if narrow_x86_vectors:
                    assert not flags.intersection({'avx','avx2','fma','f16c','vaes'})
                    model += DESKTOP['NARROW_VECTOR_FLAGS']
                else:
                    assert 'avx2' in flags
                receipt['x86_cpu_model'] = model
                (evidence/'cpu-flags.txt').write_text(' '.join(sorted(flags))+'\n')
            receipt['boot_id']=cmd('cat /proc/sys/kernel/random/boot_id')
            receipt['state_uuid']=cmd('blkid -s UUID -o value /dev/mapper/zuno-state')
            assert cmd('findmnt -nro SOURCE -T /state/zuno-android')=='/dev/mapper/zuno-state'
            if trace_window_boot:
                (evidence/'guest-storage-tools.txt').write_text(cmd("command -v veritysetup; command -v dmsetup; uname -r; modprobe -n -v dm_verity; ls /lib/modules/*/kernel/drivers/md/dm-verity*; dmsetup targets",check=False)+'\n')
            if not install:
                # Exercise the phone image's branch in a private mount namespace.
                mobile_check='mount --make-rprivate / && mount --bind /run/qa-form-factor /usr/lib/zunoos/device-form-factor && . /usr/lib/zunoos/android-window-layout && android() { exit 33; }; apply_window_layout'
                cmd('printf "phone\\n" >/run/qa-form-factor && unshare -m sh -ec '+shlex.quote(mobile_check))
                receipt['phone_layout_policy']='no desktop resize'
            if install:
                cmd('mkdir /run/qa-apk && mount -t 9p -o ro,trans=virtio,version=9p2000.L rc2-qa /run/qa-apk')
                cmd(f'test ! -e {REGISTRY} && test ! -d /state/zuno-android/user/waydroid/data/user/0/{notes.PACKAGE} && install -m600 -o zuno /run/qa-apk/{QA["APK"]} {FILE}')
                cmd(f'cp -p {FILE} /state/zuno-user/changed.apk && printf X | dd of=/state/zuno-user/changed.apk bs=1 seek=200 conv=notrunc status=none')
            else:
                assert receipt['boot_id']!=first['boot_id'] and receipt['state_uuid']==first['state_uuid']
                cmd(f'test ! -e {FILE} && test -f {REGISTRY}')
            return

        def move(x,y):
            q.execute('input-send-event',{'events':[{'type':'abs','data':{'axis':'x','value':round(x*32767/1023)}},{'type':'abs','data':{'axis':'y','value':round(y*32767/767)}}]})
            time.sleep(.15)
        def click(x,y):
            move(0,0)
            q.click(x,y)
        def double_click():
            move(0,0)
            move(100,148)
            for down in (True,False,True,False):
                q.execute('input-send-event',{'events':[{'type':'btn','data':{'button':'left','down':down}}]})
                time.sleep(.13)
        def event(marker,gesture):
            count=log.count(marker.encode())
            gesture()
            wait(marker,count+1,timeout=20)
        def search(name):
            chord(q,'ctrl','f')
            type_text(name)
            wait('matches=1')
            q.key('ret')
        finished=threading.Event()
        def monitor():
            while not finished.wait(4):
                markers=[line for line in bytes(log).decode(errors="replace").splitlines()
                         if any(token in line for token in ("ZUNO_APK_", "ZUNO_ANDROID_READY", "ZUNO_ANDROID_TABLET",
                                 'android-app[', "ZUNO_GUIDED APK_ICON", "APK_QA_STATE", "Failed to start zuno-apk"))]
                (evidence/'progress.log').write_text('\n'.join(markers[-35:])+'\n')
        thread=threading.Thread(target=monitor,daemon=True)
        thread.start()
        try:
            if install:
                event('ZUNO_DESKTOP PAGE id=1',lambda:click(405,719))
                search('changed')
                event('ZUNO_GUIDED UNSUPPORTED',double_click)
                chord(q,'ctrl','f')
                q.key('esc')
                search('notepad-3')
                event('ZUNO_GUIDED REVIEW',double_click)
                capture('installer-review')
                click(280,263)
                cmd(f'test ! -e /run/zuno-apk-inbox/installer.apk && test ! -e {REGISTRY}')
                event('ZUNO_GUIDED REVIEW',double_click)
                event('ZUNO_GUIDED CONFIRMED',lambda:click(112,260))
                # Check service failure while waiting for the first Android boot.
                cmd(f'for i in $(seq 1 1030); do test -e {REGISTRY} && exit 0; systemctl is-failed --quiet zuno-apk@install.service && exit 1; sleep 1; done; exit 1',timeout=1100)
                wait('ZUNO_APK_INSTALLED',timeout=10)
                wait('ZUNO_GUIDED INSTALLED',timeout=45)
                cmd(f'rm {FILE} /state/zuno-user/changed.apk && test ! -e /run/zuno-apk-inbox/installer.apk')
                event('ZUNO_DESKTOP PAGE id=4',lambda:click(112,260))
            else:
                # The first post-login pointer event can arrive before the dock has focus.
                # Opening Applications is idempotent and precedes the benchmark clock.
                marker = 'ZUNO_DESKTOP PAGE id=4'
                expected = log.count(marker.encode()) + 1
                for attempt in range(3):
                    click(613,719)
                    try:
                        wait(marker,expected,timeout=10)
                        break
                    except TimeoutError:
                        if attempt == 2:
                            raise
            time.sleep(2)
            capture('applications')
            if benchmark:
                cmd('! systemctl is-active --quiet zuno-android-settings.service && test ! -e /run/zuno-android/user/ready && ! grep -lFx system_server /proc/[0-9]*/comm 2>/dev/null | grep -q .')
                receipt['android_inactive_before_click'] = True
            if trace_window_boot:
                watcher = """until p=$(systemctl show -p MainPID --value zuno-android-settings) && [ "$p" -gt 1 ]; do sleep 1; done
a() { timeout 5 nsenter -t "$p" -m -n -- lxc-attach -P /var/lib/waydroid/lxc -n waydroid -- /system/bin/env PATH=/system/bin:/system/xbin "$@"; }
until a cmd window logging enable-text WM_DEBUG_BOOT WM_DEBUG_SCREEN_ON | grep -Eqi 'start|enabled|logging'; do sleep 2; done"""
                cmd('systemd-run --quiet --unit=qa-window-trace -- /bin/sh -c '+shlex.quote(watcher))
            if series >= 5 and benchmark and arch == 'amd64':
                cpus = q.execute('query-cpus-fast')
                memory = q.execute('query-memory-size-summary')['base-memory']
                disks = q.execute('query-block')
                medium = next(d['inserted'] for d in disks if d.get('device') == 'zuno-droidprofile')
                assert len(cpus) == 4 and memory == 4096 * 1024**2
                assert medium['ro'] and medium['drv'] == ('qcow2' if candidate == 'cold-r10' else 'raw')
                receipt['qemu_profile'] = dict(cpus=len(cpus), memory_bytes=memory,
                                               media_format=medium['drv'], readonly=medium['ro'])
            if series >= 4 and benchmark and arch == 'amd64':
                initial_jit = q.execute('human-monitor-command', {'command-line':'info jit'})
                (evidence/'tcg-before-icon.txt').write_text(str(initial_jit)+'\n')
            if prepared_state or prepare_art:
                art_marker = '/state/zuno-apk-registry/art-$(cat /usr/lib/zunoos/android-art-id)'
                cmd(('test -f ' if prepared_state else 'test ! -e ')+art_marker)
                receipt['art_cache_present_before_click'] = prepared_state
            def media_reads():
                for device in q.execute('query-blockstats'):
                    if device.get('device') == 'zuno-droidprofile':
                        stats = device['stats']
                        return {key: stats[key] for key in ('rd_bytes', 'rd_operations')}
                return {}

            track_reads = benchmark and series >= 10 and arch == 'amd64'
            initial_reads = media_reads() if track_reads else {}
            clicked = time.monotonic()
            event('ZUNO_GUIDED APK_ICON',lambda:click(735,415))
            # The service may still be bringing up the Android runtime on a cold boot.
            cmd('for i in $(seq 1 510); do systemctl is-failed --quiet zuno-apk@launch.service && exit 1; '
                '{ test -e /run/zuno-android/user/ready || test -e /run/zuno-android/app-ready; } && ! systemctl list-jobs --plain --no-legend zuno-apk@launch.service | grep -q . && exit 0; '
                'if [ $((i%10)) = 0 ]; then echo "APK_QA_STATE $(systemctl show -p SubState --value zuno-apk@launch.service)" >/dev/console; fi; sleep 2; done; exit 1',timeout=1100)
            wait('ZUNO_APK_LAUNCHED',timeout=30)
            pid=cmd('systemctl show -p MainPID --value zuno-android-settings.service')
            assert pid.isdecimal() and int(pid)>1
            def android_cmd(command,**opts):
                return cmd(f'a() {{ nsenter -t {pid} -m -n -- lxc-attach -P /var/lib/waydroid/lxc -n waydroid -- /system/bin/env PATH=/system/bin:/system/xbin "$@"; }}; '+command,**opts)
            receipt['launcher_activity']=android_cmd("a dumpsys activity activities | sed -n '/topResumedActivity/p' | head -1")
            assert notes.PACKAGE+'/' in receipt['launcher_activity']
            # Android can return the activity heading before the app process responds
            # to dumpsys. Keep that waiting time in the host click-to-window timing.
            for attempt in range(4):
                config=android_cmd('a dumpsys -t 8 activity top | grep -E "ACTIVITY |mCurrentConfig=|mConfiguration=" | tail -20')
                (evidence/'android-window.txt').write_text(config+'\n')
                current=config.rsplit('ACTIVITY ',1)[-1]
                dimensions=re.search(r'\bsw(\d+)dp w(\d+)dp h(\d+)dp',current)
                if notes.PACKAGE+'/' in current and dimensions:
                    break
                if attempt < 3:
                    time.sleep(1)
            else:
                raise RuntimeError("Missing effective Notepad configuration: "+current)
            shortest,width,height=map(int,dimensions.groups())
            receipt['app_dp']=dict(smallest=shortest,width=width,height=height)
            assert shortest>=600 and width>height and ' land ' in current,current
            # The Android foreground activity may run while Waydroid still hides its surface.
            # Compare the central desktop (exclude clock, dock, pointer and request status).
            region=(300,80,720,395)
            with Image.open(evidence/'applications.png') as img:
                before=img.convert('RGB').crop(region)
            for _ in range(15):
                capture('launched-from-zunoos')
                with Image.open(evidence/'launched-from-zunoos.png') as img:
                    delta=ImageChops.difference(before,img.convert('RGB').crop(region)).convert('L')
                histogram=delta.histogram()
                receipt['visible_changed_pixels']=sum(histogram[24:])
                if receipt['visible_changed_pixels']>12000: break
                time.sleep(1)
            else:
                raise RuntimeError("Android activity did not display a window over Applications")
            if benchmark:
                receipt['click_to_verified_window_seconds']=round(time.monotonic()-clicked,2)
                if initial_reads:
                    final_reads = media_reads()
                    receipt['android_media_reads'] = {key: final_reads[key] - value for key, value in initial_reads.items()}
                if series >= 4 and arch == 'amd64':
                    window_jit = q.execute('human-monitor-command', {'command-line':'info jit'})
                    (evidence/'tcg-at-window.txt').write_text(str(window_jit)+'\n')
            if series >= 4 and arch == 'amd64':
                receipt['tcg_cache_mib_requested'] = tcg_cache_mib
                rss = subprocess.run(['ps','-o','rss=','-p',str(q.process.pid)],capture_output=True,text=True)
                if rss.returncode == 0 and rss.stdout.strip().isdigit():
                    receipt['host_qemu_rss_at_window_kib'] = int(rss.stdout.strip())
            def density_check():
                # Exercise the same worker against a known high logical density.
                android_cmd('a wm density 240 && a wm density | grep -Fx "Override density: 240"')
                cmd('systemctl start zuno-apk@launch.service',timeout=240)
                for _ in range(8):
                    cfg=android_cmd('a dumpsys activity top | grep -E "ACTIVITY |mCurrentConfig=" | tail -20').rsplit('ACTIVITY ',1)[-1]
                    size=re.search(r'\bsw(\d+)dp w(\d+)dp h(\d+)dp',cfg)
                    if notes.PACKAGE+'/' in cfg and size and int(size[1])>=600 and int(size[2])>int(size[3]): break
                    time.sleep(1)
                else:
                    raise RuntimeError("High-density tablet layout failed: "+cfg)
                receipt['density_challenge']=dict(input_dpi=240,smallest_dp=int(size[1]),width_dp=int(size[2]),height_dp=int(size[3]))
                (evidence/'density-challenge.txt').write_text(cfg+'\n')
            def cold_read_check():
                if series >= 3 and arch == 'amd64':
                    jit = q.execute('human-monitor-command', {'command-line':'info jit'})
                    (evidence/'qemu-tcg.txt').write_text(str(jit)+'\n')
                if candidate in ('cold-r3','cold-r4','cold-r5','cold-r6','cold-r7','cold-r8','cold-r9','cold-r10','cold-r11','cold-r12','cold-r13','cold-r14','cold-r15','cold-r16','cold-r17','cold-r18','cold-r19'):
                    android_cmd('for i in $(seq 1 90); do [ "$(a getprop sys.boot_completed)" = 1 ] && break; sleep 1; done; test "$(a getprop sys.boot_completed)" = 1',timeout=120)
                    foreground = android_cmd("a dumpsys activity activities | sed -n '/topResumedActivity/p' | head -1")
                    assert notes.PACKAGE+'/' in foreground, foreground
                    receipt['foreground_after_boot_completed'] = foreground
                if candidate in ('cold-r5','cold-r6','cold-r7','cold-r8','cold-r9','cold-r10','cold-r11','cold-r12','cold-r13','cold-r14','cold-r15','cold-r16','cold-r17','cold-r18','cold-r19'):
                    probe = "import sys; sys.path.insert(0,'/usr/lib/waydroid'); import tools.actions.app_manager"
                    used = cmd(f'nsenter -t {pid} -m -- python3 -B -v -c '+shlex.quote(probe)+" 2>&1 | grep -F 'code object from' | grep -F '/waydroid/tools/actions/__pycache__/app_manager.'")
                    assert '.pyc' in used
                    receipt['waydroid_loaded_shipped_bytecode'] = True
                events = android_cmd("a logcat -b events -d -s boot_progress_start:I boot_progress_system_run:I boot_progress_pms_ready:I boot_progress_enable_screen:I am_anr:I am_crash:I | tail -35")
                (evidence/'framework-events.txt').write_text(events+'\n')
                if series >= 2:
                    boot = android_cmd("a logcat -d -b system -b main -b events | grep -Ei 'wm_boot|screen_enable|enableScreen|[Bb]oot.*(complete|animation|finished)|boot_progress|[Tt]imed out|[Tt]imeout waiting|startHome|Displayed .*Launcher|Launching Home' | grep -v 'took to complete:' | tail -80",check=False)
                    (evidence/'android-boot-timing.txt').write_text(boot+'\n')
                if series >= 4:
                    timings = android_cmd("a logcat -b system -b main -d -s SystemServerTiming:V Zygote:V | grep -E 'took to complete: [0-9]{3,}ms|preloaded .* classes|Preloading shared' | tail -90",check=False)
                    (evidence/'service-timing.txt').write_text(timings+'\n')
                    memory=cmd("grep -E '^(MemAvailable|Cached|MemTotal|SwapFree|SwapTotal):' /proc/meminfo; cat /proc/pressure/memory; for i in /sys/block/loop*; do if test -f \"$i/loop/backing_file\"; then cat \"$i/loop/backing_file\" \"$i/queue/read_ahead_kb\"; fi; done", check=False)
                    (evidence/'guest-memory.txt').write_text(memory+'\n')
                    unit = cmd('systemctl show zuno-android-pack -p ExecMainStartTimestampMonotonic -p ExecMainExitTimestampMonotonic')
                    times = dict(line.split('=', 1) for line in unit.splitlines())
                    elapsed = int(times['ExecMainExitTimestampMonotonic']) - int(times['ExecMainStartTimestampMonotonic'])
                    if elapsed > 0:
                        receipt['pack_service_seconds'] = round(elapsed / 1_000_000, 3)
                if prepare_art:
                    cmd('for i in $(seq 1 780); do test -f '+art_marker+' && exit 0; systemctl is-failed --quiet zuno-android-optimize && exit 1; sleep 2; done; exit 1',timeout=1600)
                    detail = cmd('systemctl show zuno-android-optimize -p Result -p ExecMainStartTimestampMonotonic -p ExecMainExitTimestampMonotonic; journalctl -b -u zuno-android-optimize --no-pager -o cat | tail -12')
                    (evidence/'art-preparation.txt').write_text(detail+'\n')
                    assert 'Result=success' in detail
                    receipt['art_prepared'] = True
                if series >= 8 and arch == 'amd64':
                    policy = android_cmd('a getprop | grep -E "usap|low_ram|dalvik.vm.*heap|dalvik.vm.*dex2oat|zygote"')
                    procs = android_cmd('a ps -A -o PID,NAME | grep -Ei "usap|zygote|launcher|systemui|webview"')
                    init = android_cmd('a cat /system/etc/init/hw/init.zygote64_32.rc', check=False)
                    (evidence/'runtime-policy.txt').write_text(policy+'\n'+procs+'\n'+init+'\n')
                    unlock = android_cmd('a logcat -d -v monotonic -b events | grep -Ei "uc_.*unlock|am_user_state|boot_progress_enable_screen|boot_progress_ams_ready" | tail -24', check=False)
                    (evidence/'unlock-timing.txt').write_text(unlock+'\n')
                if series == 7 and arch == 'amd64':
                    slow = android_cmd("a logcat -d -b system -b main | grep -Ei 'waited one second|waited [0-9]+ms|timed out waiting|took [0-9]{4,}ms|WaitForGcToComplete blocked|Slow dispatch took' | tail -90",check=False)
                    (evidence/'android-startup-waits.txt').write_text(slow+'\n')
                if series >= 7 and candidate in ('cold-r14','cold-r15','cold-r16','cold-r17','cold-r18','cold-r19'):
                    assert android_cmd('a getprop ro.zygote.disable_gl_preload') == 'true'
                    receipt['deferred_gl_preload'] = True
                if series == 6 and arch == 'amd64':
                    processes = android_cmd("a logcat -d -b events -s am_proc_start:I am_proc_bound:I wm_activity_launch_time:I am_uid_running:I | tail -180",check=False)
                    (evidence/'android-process-starts.txt').write_text(processes+'\n')
                    filters = android_cmd(r"a dumpsys package dexopt | grep -E -A3 '^  \[(com.android.settings|com.android.providers.settings|com.android.permissioncontroller|com.android.providers.media.module|com.android.webview|com.android.phone)\]' | head -38",check=False)
                    (evidence/'boot-package-filters.txt').write_text(filters+'\n')
                if series >= 5 and arch == 'amd64':
                    dex = android_cmd(r'a dumpsys package dexopt | grep -E -A4 "^  \[(com.android.systemui|com.android.launcher3|com.farmerbb.notepad)\]" | head -35; a getprop ro.zygote; a getprop ro.build.version.sdk; a getprop dalvik.vm.systemservercompilerfilter; a ls -l /system/framework/oat/x86_64/services.odex',check=False)
                    (evidence/'android-art.txt').write_text(dex+'\n')
                    if prepare_art or prepared_state:
                        packages = ['com.android.systemui','com.android.launcher3','com.farmerbb.notepad']
                        if candidate in ('cold-r13','cold-r14','cold-r15','cold-r16','cold-r17','cold-r18','cold-r19'):
                            packages += ['com.android.settings','com.android.phone','com.android.inputmethod.latin']
                            dex += android_cmd(r'a dumpsys package dexopt | grep -E -A3 "^  \[(com.android.settings|com.android.phone|com.android.inputmethod.latin)\]"')
                            (evidence/'android-art-boot-packages.txt').write_text(dex+'\n')
                        if candidate == 'cold-r16' or (series == 8 and candidate == 'cold-r15'):
                            services = (ROOT/'config/app-profiles/android-art-startup-services').read_text().split()
                            if candidate == 'cold-r16':
                                packages += services
                            targets = '|'.join(re.escape(name) for name in services)
                            command = "a dumpsys package dexopt | grep -E -A4 " + shlex.quote(r'^  \[('+targets+r')\]')
                            dex += '\n' + android_cmd(command)
                            (evidence/'art-services.txt').write_text(dex+'\n')
                        for package in packages:
                            pattern = r'\['+re.escape(package)+r'\]\s+path:[^\n]+\s+x86_64: \[status=speed\]'
                            assert re.search(pattern,dex), (package,dex)
                        receipt['art_speed_verified'] = True
                    usage = android_cmd('a du -sk /data/dalvik-cache /data/app',check=False)
                    (evidence/'art-storage-kib.txt').write_text(usage+'\n')
                    early = android_cmd("a logcat -b all -d | grep -Ei 'odsign|odrefresh|dex2oat|DexOpt:|ACTION_USER_UNLOCKED|odex has changed|materialize|art_apex' | head -60",check=False)
                    (evidence/'android-art-boot.txt').write_text(early+'\n')
                if candidate in ('cold-r9','cold-r10','cold-r11','cold-r12','cold-r13','cold-r14','cold-r15','cold-r16','cold-r17','cold-r18','cold-r19'):
                    device = cmd('findmnt -nro SOURCE /run/zuno-android-pack')
                    name = cmd('dmsetup info -c --noheadings -o name '+shlex.quote(device)).strip()
                    state = cmd('dmsetup status '+shlex.quote(name))
                    (evidence/'verity-state.txt').write_text(device+'\n'+name+'\n'+state+'\n')
                    assert re.fullmatch(r'zuno-pack-\d+',name) and re.search(r'\bverity V\b',state), (device,name,state)
                    receipt['read_verified_mapping'] = state
                    if candidate in ('cold-r17','cold-r18','cold-r19'):
                        table = cmd('dmsetup table '+shlex.quote(name))
                        backing = cmd('p=$(readlink -f /dev/disk/by-id/virtio-zuno-droidprofile); cat "/sys/class/block/${p##*/}/dev"').strip()
                        words = table.split()
                        metadata = (pack.parent/'verity-format.txt').read_text()
                        verified_hash = re.search(r'^Root hash:\s+([a-f0-9]{64})$', metadata, re.M)[1]
                        assert words[2:6] == ['verity','1',backing,backing] and words[11] == verified_hash
                        (evidence/'active-verity-table.txt').write_text(table+'\n'+backing+'\n')

                    receipt['pack_mapping_name'] = name
                    if label == 'verity-2':
                        probe_src = (ROOT/'scripts/android-resident-image-ranges.py').read_text()
                        snapshot = cmd(f'nsenter -t {pid} -m -- python3 -c '+shlex.quote(probe_src),timeout=60)
                        (evidence/'image-cache.json').write_text(json.dumps(json.loads(snapshot))+'\n')
                    fixture = (ROOT/'scripts/test-android-verity-read.sh').read_text()
                    probe = cmd('bash -c '+shlex.quote(fixture), timeout=120)
                    assert 'ZUNO_GUEST_VERITY_REFUSED_DAMAGED_BLOCK' in probe, probe
                    (evidence/'verity-refusal.txt').write_text(probe+'\n')
                if candidate == 'cold-r8':
                    journal = cmd("journalctl -b -u zuno-android-pack.service --no-pager -o cat")
                    (evidence/'pack-service.txt').write_text(journal+'\n')
                    marker = 'ZUNO_PACK_RANGES_VERIFIED android'
                    if marker not in journal:
                        diagnostic = cmd('systemctl cat zuno-android-pack; ls -l /usr/lib/zunoos/*pack*; cat /usr/lib/zunoos/android-pack.{pin,ranges}; findmnt /run/zuno-android-pack; bash -x /usr/lib/zunoos/verify-pack-ranges /dev/disk/by-id/virtio-zuno-droidprofile "$(blockdev --getsize64 /dev/disk/by-id/virtio-zuno-droidprofile)" /usr/lib/zunoos/android-pack.pin /usr/lib/zunoos/android-pack.ranges',check=False,timeout=120)
                        (evidence/'pack-diagnostic.txt').write_text(diagnostic+'\n')
                    assert marker in journal, journal
                    receipt['pack_range_verification'] = marker
                if candidate in ('cold-r6','cold-r7','cold-r8','cold-r9','cold-r10','cold-r11','cold-r12','cold-r13','cold-r14','cold-r15','cold-r16','cold-r17','cold-r18','cold-r19'):
                    wallpaper = android_cmd('a cmd overlay lookup android android:bool/config_checkWallpaperAtBoot').strip()
                    (evidence/'wallpaper-config.txt').write_text(wallpaper+'\n')
                    (evidence/'desktop-overlay.txt').write_text(android_cmd('a getprop ro.zuno.desktop_wallpaper; a cmd overlay list | grep -F org.zunoos.android.desktopwallpaper; a pm path org.zunoos.android.desktopwallpaper; a ls -lZ /product/overlay | grep Zuno; a logcat -d -b all | grep -Ei "org.zunoos.android.desktopwallpaper|ZunoDesktopWallpaper|failed to generate idmap" | tail -16',check=False)+'\n')
                    assert wallpaper == 'false', wallpaper
                    assert android_cmd('a cmd overlay lookup android android:bool/config_enableWallpaperService').strip() == 'true'
                    receipt['android_wait_for_wallpaper'] = False
                if trace_window_boot:
                    details = android_cmd("a logcat -b system -b main -d | grep -Ei 'boot is waiting|haveWall|performEnableScreen|BOOT TIMEOUT|policy.*ready|keyguard.*drawn|waiting for window' | tail -60",check=False)
                    (evidence/'window-boot.txt').write_text(details+'\n')
                    (evidence/'wallpaper-config.txt').write_text(android_cmd('a cmd overlay lookup android android:bool/config_checkWallpaperAtBoot',check=False)+'\n')
                assert not list(evidence.glob('*-warning.xml')), 'Android displayed an unresponsive dialog'
                assert not re.search(r'am_(anr|crash).*com[.]android[.]systemui',events,re.I), events
            after_read = None
            if benchmark:
                after_read = cold_read_check
            elif not install and candidate == 'tablet-r4':
                after_read = density_check
            receipt['notepad']=notes.run(arch,evidence,android_cmd,capture,phase='seed' if install else 'read',
                expected_note=None if install else first['notepad']['note'],launched_from_desktop=True,
                after_read=after_read)
            receipt['runtime_stop_result']=cmd('systemctl show -p Result --value zuno-android-settings.service')
            if candidate in ('cold-r9','cold-r10','cold-r11','cold-r12','cold-r13','cold-r14','cold-r15','cold-r16','cold-r17','cold-r18','cold-r19'):
                mapping = shlex.quote(receipt['pack_mapping_name'])
                cmd('for i in $(seq 1 25); do if ! dmsetup info '+mapping+' >/dev/null 2>&1; then exit 0; fi; sleep 1; done; exit 1')
                receipt['pack_mapping_released'] = True
            if candidate in ('tablet-r3','tablet-r4','cold-r2','cold-r3','cold-r4','cold-r5','cold-r6','cold-r7','cold-r8','cold-r9','cold-r10','cold-r11','cold-r12','cold-r13','cold-r14','cold-r15','cold-r16','cold-r17','cold-r18','cold-r19'):
                assert receipt['runtime_stop_result']=='success', receipt['runtime_stop_result']
        except Exception:
            if q.process.poll() is None:
                capture('failure')
            raise
        finally:
            finished.set()
            thread.join()
            try:
                journal = 'QEMU exited before journal readback.'
                if q.process.poll() is None:
                    journal = cmd('journalctl -b -u zuno-apk@install -u zuno-apk@launch -u zuno-android-settings --no-pager -o cat | tail -65',check=False,timeout=60)
            except TimeoutError:
                journal = 'Optional journal readback timed out. See the desktop serial log.'
            (evidence/'android-service.log').write_text(journal+'\n')
    DESKTOP['run'](arch,base,overlay,evidence,image_format='qcow2',authorization=exercise,
                   qa_share=MEDIA if install else None,profile_disks=[profile_disk],
                   memory_mib=4096 if arch=='amd64' else 3072,vcpus=vcpus or (4 if arch=='amd64' else 2),shutdown_via_console=True,tcg_cache_mib=tcg_cache_mib,compact_x86_cpu=compact_x86_cpu,narrow_x86_vectors=narrow_x86_vectors)
    (evidence/'pass.json').write_text(json.dumps(receipt,indent=2)+'\n')
    print('GUIDED_APK_PASS',arch,phase,flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('arch',choices=['amd64','arm64'])
    p.add_argument('label')
    p.add_argument('phase',choices=['install','reboot'])
    p.add_argument('--parent')
    p.add_argument('--benchmark',action='store_true')
    p.add_argument('--candidate',choices=('tablet-r2','tablet-r3','tablet-r4','cold-r2','cold-r3','cold-r4','cold-r5','cold-r6','cold-r7','cold-r8','cold-r9','cold-r10','cold-r11','cold-r12','cold-r13','cold-r14','cold-r15','cold-r16','cold-r17','cold-r18','cold-r19'),default='tablet-r4')
    p.add_argument('--series',type=int,choices=(1,2,3,4,5,6,7,8,9,10),default=1)
    p.add_argument('--tcg-cache-mib',type=int,choices=(1024,1536,2048))
    p.add_argument('--vcpus',type=int,choices=(2,4,6,8))
    p.add_argument('--narrow-x86-vectors',action='store_true',help='Limit compact x86 TCG to 128-bit SIMD')
    p.add_argument('--compact-x86-cpu',action='store_true')
    p.add_argument('--trace-window-boot',action='store_true')
    p.add_argument('--prepare-art',action='store_true')
    p.add_argument('--prepared-state',action='store_true')
    p.add_argument('--control-state',action='store_true')
    run(**vars(p.parse_args()))
