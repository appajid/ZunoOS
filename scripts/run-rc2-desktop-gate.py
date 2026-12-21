"""Exercise the signed RC2 R2 desktop through QEMU input, scanout and guest probes."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import runpy
import shutil
import time

from test_desktop import chord

ROOT = Path(__file__).resolve().parents[1]
AUTH = runpy.run_path(str(ROOT/'scripts/run-rc2-authorization.py'))
D, S, V, sha = (AUTH[k] for k in ('DESKTOP','SIGNED','VERSION','sha'))
RELEASES = AUTH['RC1'].parent


def prepare(arch, path):
    media = AUTH['signed_r2_evidence']()['architectures'][arch]
    root = V['R2']/arch/'managed-alpha.squashfs'
    assert media['updates']['root_sha256'] == sha(root)
    path.mkdir(mode=0o700)
    image = S['seed_slots'](arch,path)
    V['write_slot_a'](V['RC1']/arch/'fresh-installed.img',root,image,path)
    image.chmod(0o400)
    if arch=='arm64':
        runpy.run_path(str(ROOT/'scripts/prepare-arm64-uefi-rtc-dtb.py'))['prepare_dtb'](path/'profile.dtb')
    share = path/'probes'
    share.mkdir()
    for name in ('m110-a11y-gui','m110-a11y-denied'):
        shutil.copyfile(ROOT/'build'/f'm10.10-final-{arch}'/name,share/name)
        (share/name).chmod(0o555)
    shutil.copy2(ROOT/'tests/rc2-desktop/password-accessibility.sh',share/'password-accessibility.sh')
    share.chmod(0o755)
    (path/'identity.json').write_text(json.dumps({'architecture':arch,'root_sha256':sha(root),
        'signed_index_sha256':AUTH['R2_INDEX_SHA'],'qa_base_sha256':sha(image)},indent=2)+'\n')

MODES = {'access':(1024,768,1),'default':(1024,768,1),'desktop':(1024,768,1),'input':(1024,768,1),'wide':(1280,800,1),
         'double':(2048,1536,2),'hotplug':(1024,768,1)}


def run_case(arch, mode, base, output, engineering=False, ordinary=False):
    case = base/f'{mode}-{output.parents[1].name}'
    case.mkdir()
    identity = json.loads((base/'identity.json').read_bytes())
    assert identity['root_sha256']==AUTH['signed_r2_evidence']()['architectures'][arch]['updates']['root_sha256']
    assert identity['qa_base_sha256']==sha(base/'slots.qcow2')
    image = base/'slots.qcow2'
    if engineering:
        out=RELEASES/'Managed-Alpha-1.3.1-QEMU-RC2-R2-Desktop-Fix-Engineering'/arch
        payload=out/'desktop-fix.squashfs'
        digest=(out/'root.sha256').read_text().split()[0]
        assert sha(payload)==digest and digest!=identity['root_sha256']
        source=V['RC1']/arch/'fresh-installed.img'
        image=case/'engineering.qcow2'
        S['overlay'](source,image)
        V['write_slot_a'](source,payload,image,case)
        image.chmod(0o400)
        identity.update({'engineering_root_sha256':digest,'signed_candidate_result':False})
    elif ordinary:
        if mode not in ('default', 'wide', 'double'):
            raise ValueError('Ordinary boot probes use graphical controls only')
        source = V['RC1']/arch/'fresh-installed.img'
        payload = V['R2']/arch/'managed-alpha.squashfs'
        assert sha(payload) == identity['root_sha256']
        image = case/'ordinary.qcow2'
        S['overlay'](source,image)
        V['write_slot_a'](source,payload,image,case)
        image.chmod(0o400)
    run_profile(arch, mode, base, case, image, output, identity, '1.3.1')


def run_profile(arch, mode, base, case, image, output, identity, version):
    physical_w, physical_h, scale = MODES[mode]
    width, height = physical_w//scale, physical_h//scale
    results = []

    def exercise(phase, q, log, action, wait, login, capture, send, type_text):
        def command(name, shell):
            marker = 'RC2_DESK_'+name+'_'
            offset=len(log)
            send(f'( {shell} ); printf "\\n{marker}%d_END\\n" "$?"')
            end=time.monotonic()+130
            while time.monotonic()<end:
                match=re.search(re.escape(marker.encode())+rb'(\d+)_END',bytes(log[offset:]))
                if match:
                    if match[1]!=b'0':
                        raise RuntimeError(name+' guest check failed')
                    results.append(name)
                    return bytes(log[offset:offset+match.start()])
                time.sleep(.1)
            raise TimeoutError(name)
        if phase=='greeter' and mode in ('default','wide','double'):
            return
        if phase=='greeter':
            action('RC2_DESK_SHELL_READY',lambda:send("stty -echo; printf '\\nRC2_DESK_''SHELL_READY\\n'"))
            command('ROOT',f'findmnt -n -o OPTIONS / | grep -Eq "(^|,)ro(,|$)" && test "$(cat /usr/lib/zunoos/system-version)" = {version}')
            return
        def settings():
            action('role=settings width=800 height=680 maximized=0 activated=1',lambda:chord(q,'ctrl','2'))
        def close_settings():
            action('role=launcher',lambda:q.key('esc'))
            time.sleep(.35)
        def files():
            action('ZUNO_DESKTOP PAGE id=1',lambda:chord(q,'ctrl','1'))
        def maximize(w,h):
            action(f'role=settings width={w} height={h} maximized=1',lambda:q.key('f10'))
        def portal():
            action('M5_PICKER_REQUEST',lambda:q.key('o'))
            wait('role=picker')
            time.sleep(.7)
            focus='role=settings width=800 height=680 maximized=0 activated=1'
            previous=log.count(focus.encode())
            action('FILE_READ opened=',lambda:q.key('ret'))
            wait(focus,previous+1)
        def select_tablet():
            tablet=next(m for m in q.execute('query-mice') if m['absolute'])
            q.execute('human-monitor-command',{'command-line':f'mouse_set {tablet["index"]}'})
            assert any(m['current'] and m['absolute'] for m in q.execute('query-mice'))
        def choose(index):
            q.execute('input-send-event',{'events':[{'type':'abs','data':{'axis':axis,'value':0}} for axis in ('x','y')]})
            time.sleep(.25)
            action('ZUNO_INPUT_MENU open=1',lambda:q.click(925,16))
            q.key('home')
            for _ in range(index):
                q.key('down')
            action(f'ZUNO_INPUT_SELECTED id={index} saved=1',lambda:q.key('ret'))
            time.sleep(.25)

        if mode=='access':
            command('PROBES','mkdir -p /run/desk-probes && mount -t 9p -o ro,trans=virtio rc2-qa /run/desk-probes')
            files()
            chord(q,'ctrl','n')
            type_text('ax-unicode.txt')
            q.key('tab')
            for key in ('alt_r','apostrophe','e'):
                q.key(key)
            action('FILE_ACTION kind=5 ok=1',lambda:chord(q,'ctrl','s'))
            command('UNICODE_TEXT','runuser -u zuno -- env DBUS_SESSION_BUS_ADDRESS=unix:path=/run/zuno-bus/bus /run/desk-probes/m110-a11y-gui file')
            action('LOCK_MAPPED',lambda:chord(q,'meta_l','l'))
            type_text('abc')
            command('PASSWORD','runuser -u zuno -- sh /run/desk-probes/password-accessibility.sh')
            q.key('esc')
            login()
            action('ZUNO_M103 APPEARANCE_OPEN',lambda:q.key('f7'))
            action('ZUNO_M103 PREFERENCE kind=color light=1',lambda:q.key('l'))
            q.key('esc')
            settings()
            action('ZUNO_INPUT_SETTINGS_OPEN source=ui',lambda:q.key('k'))
            action('ZUNO_M152_SETTINGS_FOCUS index=6',lambda:q.key('end'))
            maximize(1024,768)
            capture('light-focus')
            q.key('esc')
            close_settings()
            # Hot-add and then remove a supplemental USB tablet. Require the guest
            # seat to enumerate both transitions and its original pointer to work.
            action('is a pointer',lambda:q.execute('device_add',{'driver':'usb-tablet','id':'extra-tablet'}))
            action('device removed',lambda:q.execute('device_del',{'id':'extra-tablet'}))
            select_tablet()
            choose(0)
            results.append('USB-tablet-added-removed-pointer-restored')
        elif mode=='desktop':
            command('PROBES','mkdir -p /run/desk-probes && mount -t 9p -o ro,trans=virtio rc2-qa /run/desk-probes && test -x /run/desk-probes/m110-a11y-gui')
            command('DISCOVERY',"runuser -u zuno -- busctl --address=unix:path=/run/zuno-bus/bus call org.a11y.Bus /org/a11y/bus org.a11y.Bus GetAddress | grep -F /run/zuno-a11y/bus")
            command('ISOLATION','runuser -u zuno-app -- /run/desk-probes/m110-a11y-denied')
            settings()
            command('ACCESSIBLE_ACTION','runuser -u zuno -- env DBUS_SESSION_BUS_ADDRESS=unix:path=/run/zuno-bus/bus /run/desk-probes/m110-a11y-gui settings')
            portal()
            action('ZUNO_INPUT_SETTINGS_OPEN source=ui',lambda:q.key('k'))
            q.key('home')
            for pos in (6,5,4,3,2,1,0):
                action(f'ZUNO_M152_SETTINGS_FOCUS index={pos}',lambda:chord(q,'shift','tab'))
            for pos in (1,2,3,4,5,6):
                action(f'ZUNO_M152_SETTINGS_FOCUS index={pos}',lambda:q.key('tab'))
            maximize(1024,768)
            capture('settings-focus')
            q.key('esc')
            close_settings()
            action('ZUNO_M148 SYSTEM_SNAPSHOT valid=1',lambda:q.key('f12'))
            capture('system')
            q.key('esc')
            results.extend(['picker-read','reverse-forward-focus','system'])
        elif mode=='input':
            select_tablet()
            files()
            chord(q,'ctrl','n')
            type_text('gate-input.txt')
            q.key('tab')
            q.key('alt_r')
            q.key('apostrophe')
            q.key('e')
            expected='é'
            for i,word in enumerate(('kdk','क्क','క్క','க்க','ಕ್ಕ','ക്ക')):
                choose(i)
                for key in ('k','d','k'):
                    q.key(key)
                expected+=word
            choose(0)
            action('FILE_ACTION kind=5 ok=1',lambda:chord(q,'ctrl','s'))
            expected_hash=hashlib.sha256(expected.encode()).hexdigest()
            command('UTF8',f"printf '%s  %s\\n' {expected_hash} /var/lib/zuno-user/gate-input.txt | sha256sum -c -")
            chord(q,'ctrl','f')
            type_text('gate-input.txt')
            wait('matches=1',1)
            q.key('ret')
            action(f'DOCUMENT_OPEN bytes={len(expected.encode())}',lambda:q.key('ret'))
            capture('six-layouts')
            q.key('esc')
            q.key('esc')
        elif mode in ('default','wide','double'):
            wait(f'logical={width}x{height} scale={scale}')
            settings()
            maximize(width,height)
            capture('scaled-settings',(physical_w,physical_h))
            close_settings()
            results.append('verified-scanout')
        elif mode=='hotplug':
            command('DISPLAY_CYCLE','set -e; set -- /sys/class/drm/card*-Virtual-1/status; test "$#" = 1; p=$1; test "$(cat "$p")" = connected; cat /proc/sys/kernel/random/boot_id >/run/desk-boot; echo off >"$p"; test "$(cat "$p")" = disconnected; sleep 2; echo detect >"$p"; test "$(cat "$p")" = connected')
            time.sleep(1)
            files()
            capture('reconnected')
            command('BOOT_CONTINUITY','cmp /proc/sys/kernel/random/boot_id /run/desk-boot')
            # Hold anonymous-equivalent resident tmpfs pages, leaving a reserve.
            command('PRESSURE','set -e; free=$(awk \'/MemAvailable/{print int($2/1024)}\' /proc/meminfo); n=$((free-205)); test "$n" -ge 300; test "$n" -le 850; mkdir /run/desk-load; mount -t tmpfs -o size=850M tmpfs /run/desk-load; dd if=/dev/zero of=/run/desk-load/load bs=1M count=$n status=none; awk \'/MemAvailable/{print; exit !($2<320*1024 && $2>80*1024)}\' /proc/meminfo; stat -c held_bytes=%s /run/desk-load/load')
            chord(q,'ctrl','n')
            type_text('gate-pressure.txt')
            q.key('tab')
            type_text('saved under load')
            start=time.monotonic()
            action('FILE_ACTION kind=5 ok=1',lambda:chord(q,'ctrl','s'))
            elapsed=time.monotonic()-start
            command('PRESSURE_SAVE','test "$(cat /var/lib/zuno-user/gate-pressure.txt)" = "saved under load" && umount /run/desk-load')
            results.append({'save_ack_seconds':round(elapsed,3)})
            q.key('esc')
            q.key('esc')
        (output/'checks.json').write_text(json.dumps(results,indent=2)+'\n')
    D['run'](arch,image,case/'desktop.qcow2',output,authorization=exercise,
             qa_share=base/'probes' if mode in ('desktop','access') else None,image_format='qcow2',arm_wake_dtb=base/'profile.dtb' if arch=='arm64' else None,
             gpu_size=(physical_w,physical_h))
    record={'case':mode,'architecture':arch,**identity,'checks':results,'runtime_sha256':sha(output/'runtime.json')}
    (output/'gate.json').write_text(json.dumps(record,indent=2)+'\n')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('arch',choices=('amd64','arm64'))
    parser.add_argument('mode',choices=('prepare',*MODES))
    parser.add_argument('work',type=Path)
    parser.add_argument('evidence',type=Path)
    images = parser.add_mutually_exclusive_group()
    images.add_argument('--engineering',action='store_true')
    images.add_argument('--ordinary',action='store_true')
    args=parser.parse_args()
    assert args.work.resolve().is_relative_to(RELEASES) and args.work.stat().st_mode & 0o077 == 0
    os.umask(0o077)
    if args.mode=='prepare':
        prepare(args.arch,args.work/args.arch)
    else:
        run_case(args.arch,args.mode,args.work/args.arch,args.evidence.resolve()/args.arch/args.mode,args.engineering,args.ordinary)
