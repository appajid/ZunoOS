"""Cold-start the candidate service on an isolated copy of an automatically recovered guest."""
import argparse
import base64
import json
from pathlib import Path
from android_systemui_candidate import candidate_dir
import re
import runpy
import time
import threading

import apk_note_lifecycle as notes

ROOT = Path(__file__).resolve().parents[1]
QA = runpy.run_path(str(ROOT/'scripts/test-third-party-apk.py'))
D = QA['DESKTOP']
target = (ROOT/'build/android-startup-after-rollback-r1/revision-2').resolve()
prior = target.parent.with_name('dual-note-auto-rollback-r1')
sha = D['sha']


def test(arch, run, patched=False):
    target_dir = (candidate_dir(ROOT / 'build').resolve()
                  if patched else target)
    current=target_dir/arch
    current.mkdir(exist_ok=True)
    out=current/('cold-'+str(run))
    overlay=out.with_suffix('.qcow2')
    embedded=run>=2
    parent=((target_dir/'embedded-trials' if embedded else prior)/arch/'failure.qcow2').resolve(strict=True)
    source=json.loads((prior/'verified-results.json').read_bytes())['architectures'][arch]
    assert source['result']=='pass'
    if overlay.exists() or out.exists():
        raise FileExistsError(out)
    launcher=target_dir/'media/start-android-settings'
    digest=sha(ROOT/'config/app-profiles/start-android-settings')
    assert sha(launcher)==digest
    pack=QA['BUILD']/'r11'/arch
    android_pack=(current if patched else pack)/'android.squashfs'
    disks=[(pack/'windows.squashfs','zuno-winprofile',True),(android_pack,'zuno-droidprofile',True)]
    receipt=dict(arch=arch,launcher_sha256=digest,recovered_disk=str(parent),cold_run=run,embedded=embedded)
    def exercise(when,q,log,action,wait,login,capture,send,type_text):
        cmd=QA['serial_command'](log,send)
        if when=='greeter':
            wait('root@zunoos:/#')
            action('ANDROID_COLD_DIAGNOSTICS',lambda:send("stty -echo; printf '\\nANDROID_COLD_''DIAGNOSTICS\\n'"))
            cmd('grep -qw rauc.slot=A /proc/cmdline && test "$(cat /usr/lib/zunoos/system-version)" = 1.3.1 && grub-editenv /boot-state/grub/grubenv list | grep -Fx B_TRY=1')
            receipt['boot_id']=cmd('cat /proc/sys/kernel/random/boot_id')
            receipt['vm']=cmd('systemd-detect-virt --vm')
            if embedded:
                root=current/'candidate/root.squashfs'
                receipt['root_sha256']=cmd(f'head -c {root.stat().st_size} /dev/vda4 | sha256sum',timeout=420).split()[0]
                assert receipt['root_sha256']==sha(root)
            else:
                cmd('mkdir /run/android-test && mount -t 9p -o ro,trans=virtio,version=9p2000.L rc2-qa /run/android-test && install -m755 /run/android-test/start-android-settings /run/candidate-launcher && mount --bind /run/candidate-launcher /usr/lib/zunoos/start-android-settings')
            assert cmd('sha256sum /usr/lib/zunoos/start-android-settings').split()[0]==digest
            return
        def choose(index):
            q.key('home')
            for _ in range(index): q.key('right')
            q.key('ret')
        action('ZUNO_DESKTOP PAGE id=4',lambda:choose(4))
        cmd('touch /run/android-cold-start')
        start=time.monotonic()
        choose(9 if arch=='amd64' else 5)
        try:
            done=threading.Event()
            def monitor():
                while not done.wait(20):
                    recent=bytes(log).decode(errors='replace').splitlines()
                    markers=[l for l in recent if 'start-android-settings[' in l]
                    (out/'service-progress.txt').write_text('\n'.join(markers[-18:])+'\n')
            thread=threading.Thread(target=monitor,daemon=True)
            thread.start()
            try:
                wait(': ZUNO_ANDROID_SETTINGS_REQUESTED\r',timeout=840)
            finally:
                done.set()
                thread.join()

            receipt['startup_seconds']=round(time.monotonic()-start,1)
            pid=cmd('systemctl show -p MainPID --value zuno-android-settings.service')
            assert pid.isdecimal() and int(pid)>1
            function=f'a() {{ nsenter -t {pid} -m -n -- lxc-attach -P /var/lib/waydroid/lxc -n waydroid -- /system/bin/env PATH=/system/bin:/system/xbin "$@"; }}\n'
            encoded=base64.b64encode(function.encode()).decode()
            cmd(f'printf %s {encoded} | base64 -d >/run/qa-android')
            plain=cmd
            def cmd(command,**options):
                return plain('. /run/qa-android; '+command,**options)
            if patched:
                apk = cmd('a cmd package path com.android.systemui')
                assert re.fullmatch(r'package:/[A-Za-z0-9_./-]+/SystemUI\.apk', apk)
                receipt['running_systemui_sha256'] = cmd('a sha256sum ' + apk[8:]).split()[0]
                expected = (current/'image/systemui.sha256').read_text().split()[0]
                assert receipt['running_systemui_sha256'] == expected
                assert expected != 'cfd004cabd71e43930b584faf2f754cbbee9c1febe5ea3e0a142e3400537ea26'
                if target_dir.name == 'patched-r2':
                    home = cmd('a cmd package path com.android.launcher3')
                    assert re.fullmatch(r'package:/[A-Za-z0-9_./-]+/TrebuchetQuickStep\.apk', home)
                    receipt['running_launcher_sha256'] = cmd('a sha256sum ' + home[8:]).split()[0]
                    assert receipt['running_launcher_sha256'] == (current/'image/launcher.sha256').read_text().split()[0]
                receipt['systemui_pid_on_ready'] = cmd('a pidof com.android.systemui')
                assert receipt['systemui_pid_on_ready'].isdecimal()
            receipt['multiplier']=cmd('a getprop ro.hw_timeout_multiplier')
            assert (receipt['multiplier']=='15') if arch=='amd64' else (receipt['multiplier'] in ('1',''))
            def identity():
                return cmd('pandroid=$(a pidof system_server) && a cat /proc/$pandroid/stat | cut -d " " -f 1,22')
            receipt['system_server']=identity()
            assert re.fullmatch(r'\d+ \d+',receipt['system_server'])
            launches=0
            def tracked(command,**opts):
                nonlocal launches
                if command.startswith('a am start '):
                    launches+=1
                return cmd(command,**opts)
            prior_stop='systemctl stop zuno-android-settings.service && sync'
            def measure(command,**opts):
                if command==prior_stop:
                    receipt['system_server_after']=identity()
                    receipt['anr_before_stop']=cmd("find /state/zuno-android/user/waydroid/data/anr -type f -newer /run/android-cold-start -exec head -1 {} \\;")
                    receipt['note_reopened_seconds']=round(time.monotonic()-start,1)
                    (out/'before-stop.json').write_text(json.dumps(receipt,indent=2)+'\n')
                    events=cmd('a logcat -d -b events -s am_anr am_crash watchdog | tail -30')
                    (out/'android-events.txt').write_text(events+'\n')
                    if patched:
                        assert not re.search(r'\b(?:am_anr|am_crash|watchdog)\s*:',events)
                        assert cmd('a pidof com.android.systemui') == receipt['systemui_pid_on_ready']
                        crashes = cmd(r"find /state/zuno-android/user/waydroid/data/system/dropbox -type f -newer /run/android-cold-start \( -name '*_crash@*' -o -name '*_watchdog@*' -o -name '*_anr@*' \) -print")
                        assert not crashes, crashes
                return tracked(command,**opts)
            receipt['notepad']=notes.run(arch,out,measure,capture,phase='read',expected_note=source['android_note'])
            anomalies=cmd("find /state/zuno-android/user/waydroid/data/anr -type f -newer /run/android-cold-start -printf '%f\\n'")
            receipt['anr_files_through_shutdown']=anomalies.splitlines()
            assert not receipt['anr_before_stop'], 'New Android startup ANR: '+receipt['anr_before_stop']
            assert not list(out.glob('*-warning.xml')), 'Android displayed an unresponsive dialog'
            assert receipt['system_server']==receipt['system_server_after'] and launches==1
            receipt['launch_attempts']=launches
            receipt['elapsed_seconds']=round(time.monotonic()-start,1)
        finally:
            trace=cmd("journalctl -b -u zuno-android-settings.service --no-pager -o cat | tail -35; grep -E 'MemAvailable|SwapFree' /proc/meminfo; tail -15 /state/zuno-android/waydroid.log",check=False)
            (out/'startup.log').write_text(trace+'\n')
    D['run'](arch,parent,overlay,out,image_format='qcow2',expected_slot='A',authorization=exercise,
             qa_share=None if embedded else launcher.parent,profile_disks=disks,shutdown_via_console=True,
             memory_mib=4096 if arch=='amd64' else 3072,vcpus=4 if arch=='amd64' else 2)
    (out/'pass.json').write_text(json.dumps(receipt,indent=2)+'\n')
    print(arch,'COLD_START_PASS',run,receipt['startup_seconds'],flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('arch',choices=('amd64','arm64'));p.add_argument('run',type=int)
    p.add_argument('--patched', action='store_true')
    test(**vars(p.parse_args()))
