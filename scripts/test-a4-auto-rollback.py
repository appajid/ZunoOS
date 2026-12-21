"""Re-arm a signed update and observe autonomous recovery with the original saved app data."""
import argparse
import base64
import hashlib
import io
import json
from pathlib import Path
import runpy
import shlex
import time
import zipfile

import apk_note_lifecycle
from test_desktop import move

scripts = Path(__file__).resolve().parent
qa = runpy.run_path(str(scripts/'test-third-party-apk.py'))
desktop = qa['DESKTOP']
sha = desktop['sha']
build = (scripts.parent/'build').resolve()
signed = build/'a4-uninstall-ab-r1'
out = build/'a4-auto-rollback-r1'
assets = Path('/Volumes/Seagate/ZunoOS-a4-auto-rollback-r1')


def read(path):
    return json.loads(path.read_bytes())


def run(arch, app, phase, attempt):
    if arch != 'amd64' and app == '7zip':
        raise ValueError('7-Zip uses the x86-64 fixture')
    android = app == 'notepad'
    folder = out/arch/app
    folder.mkdir(parents=True,exist_ok=True)
    disk_dir = assets/arch/app
    disk_dir.mkdir(parents=True,exist_ok=True)
    evidence = folder/f'{phase}-{attempt}'
    overlay = disk_dir/(evidence.name+'.qcow2')
    accepted = folder/(phase+'-accepted.json')
    if any(p.exists() for p in (evidence,overlay,accepted)):
        raise FileExistsError(evidence)
    qualification = read(signed/'verified-results.json')
    case, = [r for r in qualification['tests'] if (r['architecture'],r['app'],r['choice'])==(arch,app,'keep')]
    assert qualification['production_signed'] and case['reinstalled_data_sha256']==case['original_sha256']
    proof=read(signed/'signed-bundle-verification.json')['architectures'][arch]
    assert all(case[k]==v for k,v in proof.items())
    root_a=build/'xarchiver-ab-r1'/arch/'root.squashfs'
    root_b=signed/arch/'root.squashfs'
    stage=read(signed/arch/f'stage-{app}-accepted.json')
    assert sha(root_b)==case['root_sha256']==stage['installed_root_sha256']
    assert sha(root_a)==stage['previous_root_sha256']
    assert sha(signed/arch/'media/managed-alpha.raucb')==proof['bundle_sha256']
    if phase=='setup':
        parent=signed/'artifacts'/arch/(Path(case['evidence']).name+'.qcow2')
    else:
        prior=read(folder/(('setup' if phase=='stage' else 'stage')+'-accepted.json'))
        parent=Path(prior['disk'])
    slot='B' if phase=='setup' else 'A'
    version='1.3.10' if slot=='B' else '1.3.9'
    result=dict(architecture=arch,app=app,phase=phase,parent=str(parent.resolve(strict=True)),disk=str(overlay),
                version=version,slot=slot,original_sha256=case['original_sha256'],**proof)
    if android:
        pack=build/'android-systemui-after-rollback-r1/patched-r2'/arch/'android.squashfs'
        profile='zuno-droidprofile'
    else:
        pack=build/'desktop-app-integration-r1/r11/amd64/windows.squashfs'
        profile='zuno-winprofile'

    def exercise(when,q,log,action,wait,login,capture,send,type_text):
        cmd=qa['serial_command'](log,send,q.process)
        saved=shlex.quote(case['saved_path'])
        if when=='greeter':
            wait('root@zunoos:/#')
            action('A4_ROLLBACK_READY',lambda:send("stty -echo; echo A4_ROLLBACK_''READY"))
            assert cmd('cat /usr/lib/zunoos/system-version')==version
            assert 'rauc.slot='+slot in cmd('cat /proc/cmdline').split()
            result['boot_id']=cmd('cat /proc/sys/kernel/random/boot_id')
            result['state_uuid']=cmd('blkid -s UUID -o value /dev/mapper/zuno-state')
            if phase!='setup':
                assert result['state_uuid']==prior['state_uuid'] and result['boot_id']!=prior['boot_id']
            result['saved_sha256']=cmd('sha256sum '+saved).split()[0]
            assert result['saved_sha256']==case['original_sha256']
            root,part=(root_a,4) if slot=='A' else (root_b,5)
            result['boot_root_sha256']=cmd(f'head -c {root.stat().st_size} /dev/vda{part} | sha256sum',timeout=450).split()[0]
            assert result['boot_root_sha256']==sha(root)
            if phase=='recover':
                result['trial_root_sha256']=cmd(f'head -c {root_b.stat().st_size} /dev/vda5 | sha256sum',timeout=450).split()[0]
                assert result['trial_root_sha256']==sha(root_b)
                result['grubenv']=cmd('grub-editenv /boot-state/grub/grubenv list')
                assert {'B_TRY=1','A_OK=1','A_TRY=0'}<=set(result['grubenv'].splitlines())
            return
        if phase=='setup':
            cmd('rauc status mark-active other && systemctl stop rauc.service && sync && grub-editenv /boot-state/grub/grubenv list | grep -Fx "ORDER=A B"')
        elif phase=='stage':
            cmd('mount -t 9p -o ro,trans=virtio,version=9p2000.L rc2-qa /state/inbox')
            status=cmd('up=/usr/lib/zunoos/zuno-update; result=$("$up" stage managed-alpha.raucb 2>&1); rc=$?; echo "$result"; '
                       'echo "$result" | grep -Fq "STAGE_BEGIN active=A" || exit 1; '
                       'for poll in $(seq 1 120); do if [ "$rc" -ne 75 ] && ! echo "$result" | grep -Fxq "ZUNO_M9 ERROR worker query timed out"; then break; fi; '
                       'sleep 3; result=$("$up" stage-status 2>&1); rc=$?; echo "$result"; done; exit "$rc"',timeout=1500)
            journal=cmd('journalctl -b --no-pager | grep -E "ZUNO_TRUST VERIFIED|INSTALL_WORKER_COMPLETE" | tail -6')
            (evidence/'update.log').write_text(status+'\n'+journal+'\n')
            assert 'STAGE_COMPLETE inactive_ready=1 reboot_required=1' in status
            assert 'ZUNO_TRUST VERIFIED manifest_sha256='+proof['manifest_sha256']+' payload_verity=1' in journal
            assert 'INSTALL_WORKER_COMPLETE verified_exit=0' in journal
            cfg='/boot-state/grub/grub.cfg'
            clean=cmd('cat '+cfg)
            env=cmd('grub-editenv /boot-state/grub/grubenv list')
            assert {'ORDER=B A','B_OK=1','B_TRY=0'}<=set(env.splitlines())
            archived=build/'dual-note-auto-rollback-r1'/arch/'install-2'
            assert clean==(archived/'boot-original.cfg').read_text().strip()
            cmd(r"sed -i 's/set rootpart=5/set rootpart=5\n  set zuno_test_fault=systemd.mask=zuno-session.service/;s/ ro rootfstype=/ $zuno_test_fault ro rootfstype=/' "+cfg)
            assert cmd('cat '+cfg)==(archived/'boot-fault.cfg').read_text().strip()
            assert cmd('grub-editenv /boot-state/grub/grubenv list')==env
            result['armed_order']=env
            cmd('sync')
        else:
            inspect_app(arch,android,cmd,q,log,action,wait,capture,case,result,evidence)
    desktop['run'](arch,parent,overlay,evidence,image_format='qcow2',authorization=exercise,
                   expected_slot=slot,failed_trial_version='1.3.10' if phase=='recover' else None,
                   qa_share=signed/arch/'media' if phase=='stage' else None,
                   profile_disks=[(pack,profile,True)],shutdown_via_console=True,
                   memory_mib=(4096 if arch=='amd64' else 3072) if android and phase=='recover' else 2048,
                   vcpus=4 if android and phase=='recover' and arch=='amd64' else 2)
    result['runtime']=read(evidence/'runtime.json')
    (evidence/'receipt.json').write_text(json.dumps(result,indent=2)+'\n')
    accepted.symlink_to(evidence.name+'/receipt.json')
    print('A4_ROLLBACK_PASS',arch,app,phase,flush=True)


def inspect_app(arch,android,cmd,q,log,action,wait,capture,case,result,evidence):
    def click(x,y):
        move(q,0,0)
        time.sleep(.2)
        q.click(x,y)
    snapshot='ZUNO_M105 SNAPSHOT valid=1 status_request=1'
    count=log.count(snapshot.encode())+1
    action('ZUNO_DESKTOP PAGE id=4',lambda:click(613,719))
    wait(snapshot,count,timeout=65)
    capture('recovered-applications')
    try:
        if android:
            action('ZUNO_GUIDED APK_ICON',lambda:click(735,415))
            wait('ZUNO_APK_LAUNCHED',timeout=720)
            pid=cmd('systemctl show -p MainPID --value zuno-android-settings')
            assert pid.isdecimal() and int(pid)>1
            def android_cmd(command,**opts):
                return cmd(f'a() {{ nsenter -t {pid} -m -n -- lxc-attach -P /var/lib/waydroid/lxc -n waydroid -- /system/bin/env PATH=/system/bin:/system/xbin "$@"; }}; '+command,**opts)
            result['notepad']=apk_note_lifecycle.run(arch,evidence,android_cmd,capture,phase='read',
                expected_note=case['note'],launched_from_desktop=True)
        else:
            raw=base64.b64decode(cmd('base64 -w0 '+shlex.quote(case['saved_path'])),validate=True)
            with zipfile.ZipFile(io.BytesIO(raw)) as archive:
                assert archive.testzip() is None and archive.namelist()==['sample.txt']
                member=archive.read('sample.txt')
            assert member==b'ZunoOS archive retention test\n'
            result['member_sha256']=hashlib.sha256(member).hexdigest()
            action('ZUNO_GUIDED ICON',lambda:click(248,208))
            wait('ZUNO_WINDOWS LAUNCH',timeout=120)
            wine_pids="grep -lxF 7zFM.exe /proc/[0-9]*/comm 2>/dev/null | cut -d/ -f3"
            cmd('for i in $(seq 1 80); do for p in $('+wine_pids+'); do '
                'grep -q winewayland.drv /proc/$p/maps && exit 0; done; sleep 1; done; exit 1')
            time.sleep(3)
            capture('workspace')
            click(164,222)
            q.key('home')
            q.key('ret')
            cmd('for i in $(seq 1 30); do for p in $('+wine_pids+'); do for fd in /proc/$p/fd/*; do '
                'case "$(readlink "$fd")" in */work/a4-check.zip) exit 0;; esac; done; done; sleep 1; done; exit 1',timeout=50)
            capture('archive-member')
            result['opened_member']='sample.txt'
            cmd('systemctl stop zuno-windows@launch.service && sync')
            assert cmd('sha256sum '+shlex.quote(case['saved_path'])).split()[0]==result['saved_sha256']
    except Exception:
        capture('app-diagnostic')
        (evidence/'app-diagnostic.log').write_text(cmd('journalctl -b -u zuno-apk@launch -u zuno-windows@launch -u zuno-android-settings --no-pager -o cat | tail -55',check=False)+'\n')
        raise


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('arch',choices=('amd64','arm64'))
    parser.add_argument('app',choices=('7zip','notepad'))
    parser.add_argument('phase',choices=('setup','stage','recover'))
    parser.add_argument('attempt',type=int)
    run(**vars(parser.parse_args()))
