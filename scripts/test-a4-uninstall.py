"""Exercise Cancel, Keep, Delete and reinstall on isolated copies of real app state."""
import argparse
import base64
import gzip
import sqlite3
import io
import json
from pathlib import Path
import runpy
import shlex
import subprocess
import tempfile
import time
import zipfile

from PIL import Image
from test_desktop import chord, move

scripts = Path(__file__).resolve().parent
qa = runpy.run_path(str(scripts/'test-third-party-apk.py'))
desktop = qa['DESKTOP']
build = (scripts.parent/'build').resolve()
out = build/'a4-guided-uninstall-r1'
android_package = 'com.farmerbb.notepad'


def run(arch, app, choice, attempt, signed=False):
    android = app=='notepad'
    if not android and arch!='amd64':
        raise ValueError('7-Zip x64 requires amd64')
    work=build/'a4-uninstall-ab-r1' if signed else out
    assets=(work/'artifacts'/arch).resolve(strict=True)
    root=(assets if signed else assets/'revision-2')/'root.squashfs'
    root_sha=desktop['sha'](root)
    if not signed:
        assert root_sha==(root.parent/'root.sha256').read_text().split()[0]
    name=f'{app}-{choice}-{attempt}'
    folder=work/arch
    folder.mkdir(exist_ok=True)
    evidence=folder/name
    overlay=assets/(name+'.qcow2')
    if evidence.exists() or overlay.exists(): raise FileExistsError(name)
    if android:
        source=build/'guided-apk-r1'/arch/'pad-boot-4.qcow2'
        original=json.loads((source.with_suffix('')/'pass.json').read_bytes())
        note=original['notepad']['note']
        media=build/'desktop-app-integration-r1/third-party-apk-r1/media'
        installer=qa['APK']
        pack=build/'android-systemui-after-rollback-r1/patched-r2'/arch/'android.squashfs'
        profile='zuno-droidprofile'
        marker='/state/zuno-apk-registry/notepad'
    else:
        source=build/'guided-7zip-r1/reboot-2.qcow2'
        media=build/'guided-7zip-r1/fixtures'
        installer='7z2606-x64.exe'
        pack=build/'desktop-app-integration-r1/r11/amd64/windows.squashfs'
        profile='zuno-winprofile'
        marker='/state/zuno-windows/.installed'
    slot='B' if signed else 'A'
    data=dict(architecture=arch,app=app,choice=choice,parent=str(source),root_sha256=root_sha)
    if signed:
        stage=json.loads((folder/f'stage-{app}-accepted.json').read_text())
        proof=json.loads((work/'signed-bundle-verification.json').read_text())['architectures'][arch]
        assert all(stage[key]==value for key,value in proof.items())
        assert stage['installed_root_sha256']==root_sha and stage['installed_slot']==slot
        assert stage['version']=='1.3.10' and stage['app']==app and stage['architecture']==arch
        base=assets/stage['disk']
        data.update(proof,slot=slot,version=stage['version'],signed_parent=str(base))
    else:
        base=assets/(name+'-slot.qcow2')
        subprocess.run(['qemu-img','create','-q','-f','qcow2','-F','qcow2','-b',source.resolve(strict=True),base],check=True)
        base.chmod(0o600)
        with tempfile.TemporaryDirectory() as scratch:
            runpy.run_path(str(scripts/'run-rc2-version.py'))['write_root_slot'](build/'notepad-ab-persistence-r1'/arch/'baseline.raw',root,base,Path(scratch),'A')
    def exercise(when,q,log,action,wait,login,capture,send,type_text):
        cmd=qa['serial_command'](log,send,q.process)
        def click(x,y):
            move(q,0,0)
            time.sleep(.18)
            q.click(x,y)
        def event(label,gesture,timeout=35):
            count=log.count(label.encode())+1
            gesture()
            wait(label,count,timeout=timeout)
        def file_sha(path):
            return cmd('sha256sum '+shlex.quote(path)).split()[0]
        def contains_note(path):
            if cmd('test -f '+shlex.quote(path)+' && echo yes',check=False)!='yes': return False
            zipped=cmd('gzip -c '+shlex.quote(path)+' | base64 -w0')
            with tempfile.TemporaryDirectory() as tmp:
                db=Path(tmp)/'note.db'
                db.write_bytes(gzip.decompress(base64.b64decode(zipped,validate=True)))
                with sqlite3.connect(db.as_uri()+'?mode=ro',uri=True) as con:
                    tables=con.execute("select name from sqlite_master where type='table'").fetchall()
                    for (t,) in tables:
                        quoted='"'+t.replace('"','""')+'"'
                        if any(note in row for row in con.execute('select * from '+quoted)): return True
            return False
        if when=='greeter':
            wait('root@zunoos:/#')
            action('A4_REMOVE_READY',lambda:send("stty -echo; echo A4_REMOVE_''READY"))
            partition='/dev/vda5' if signed else '/dev/vda4'
            if signed: assert cmd('cat /usr/lib/zunoos/system-version') == data['version']
            assert cmd(f'head -c {root.stat().st_size} {partition} | sha256sum',timeout=450).split()[0]==root_sha
            data['boot_id']=cmd('cat /proc/sys/kernel/random/boot_id')
            cmd('test -f '+marker+' && mkdir /run/a4-media && mount -t 9p -o ro,trans=virtio,version=9p2000.L rc2-qa /run/a4-media')
            if android:
                prefix='/state/zuno-android/user/waydroid/data'
                paths=cmd(f'for d in {prefix}/data/{android_package} {prefix}/user/0/{android_package}; do if test -d "$d"; then grep -rlF -- {shlex.quote(note)} "$d"; fi; done; true')
                matches=[p for p in paths.splitlines() if p.endswith('/databases/notepad.db')]
                (evidence/'note-paths.txt').write_text(paths+'\n')
                assert matches,'Previously saved note missing from app files'
                saved=matches[0]
                data['note']=note
                assert contains_note(saved)
            else:
                saved='/state/zuno-windows/prefix/drive_c/work/a4-check.zip'
                buf=io.BytesIO()
                with zipfile.ZipFile(buf,'w') as z: z.writestr('sample.txt','ZunoOS archive retention test\n')
                encoded=base64.b64encode(buf.getvalue()).decode()
                cmd(f'test ! -e {saved} && echo {encoded} | base64 -d > {saved} && chown zuno-windows:zuno-windows {saved}')
            data['saved_path']=saved
            data['original_sha256']=file_sha(saved)
            personal='/state/zuno-user/a4-personal.txt'
            cmd(f"test ! -e {personal} && echo 'personal control file' >{personal} && chown zuno:zuno {personal}")
            data['personal_sha256']=file_sha(personal)
            cmd(f'install -o zuno -m600 /run/a4-media/{installer} /state/zuno-user/{installer}')
            return

        saved=data['saved_path']
        icon_box=(679,400,711,431) if android else (193,195,227,227)
        def has_icon(label):
            capture(label)
            with Image.open(evidence/(label+'.png')) as im:
                counts=im.convert('RGB').crop(icon_box).getcolors(2000)
            target=(31,117,97) if android else (36,84,148)
            return sum(n for n,rgb in counts if max(abs(a-b) for a,b in zip(rgb,target))<=2)>250
        def apps():
            ready='ZUNO_M105 SNAPSHOT valid=1 status_request=1'
            count=log.count(ready.encode())+1
            event('ZUNO_DESKTOP PAGE id=4',lambda:click(613,719))
            wait(ready,count,timeout=55)
        def review():
            event('ZUNO_GUIDED REMOVE_REVIEW',lambda:click(740,350) if android else click(540,210))
        try:
            apps()
            assert has_icon('launcher-before')
            review()
            capture('review-default')
            event('ZUNO_M105 SNAPSHOT valid=1 status_request=1',lambda:click(100,330),timeout=55)
            cmd('test -f '+marker)
            assert file_sha(saved)==data['original_sha256'] and has_icon('after-cancel')
            review()
            if choice=='delete': click(310,235)
            capture('review-confirm')
            event('ZUNO_GUIDED REMOVED',lambda:click(280,330),timeout=700)
            cmd('test ! -e '+marker)
            if not android: cmd('test ! -e /state/zuno-windows/prefix/drive_c/7-Zip/7zFM.exe')
            assert not has_icon('launcher-after')
            event('ZUNO_DESKTOP PAGE id=1',lambda:click(405,719))
            apps()
            assert not has_icon('launcher-refreshed')
            if choice=='keep':
                assert file_sha(saved)==data['original_sha256']
            else:
                cmd('test ! -e '+shlex.quote(saved))
            assert file_sha('/state/zuno-user/a4-personal.txt')==data['personal_sha256']
            data['cancel_preserved']=True
            data['icon_absent_after_refresh']=True
            # Reinstall through Files, using the pinned installer in the same guest.
            event('ZUNO_DESKTOP PAGE id=1',lambda:click(405,719))
            chord(q,'ctrl','f');type_text('notepad-3' if android else '7z2606')
            wait('matches=1');q.key('ret');time.sleep(.5)
            event('ZUNO_GUIDED REVIEW',lambda:q.key('ret'))
            event('ZUNO_GUIDED CONFIRMED',lambda:click(110,263))
            wait('ZUNO_GUIDED INSTALLED',timeout=700)
            event('ZUNO_M105 SNAPSHOT valid=1 status_request=1',lambda:click(110,263),timeout=55)
            assert has_icon('launcher-reinstalled')
            if android:
                cmd('systemctl stop zuno-android-settings.service && sync',timeout=120)
            if choice=='keep':
                data['reinstalled_data_sha256']=file_sha(saved)
                assert data['reinstalled_data_sha256']==data['original_sha256']
            else:
                if android: assert not contains_note(saved)
                else: cmd('test ! -e '+shlex.quote(saved))
                data['original_data_absent_after_reinstall']=True
            if android and choice=='keep': assert contains_note(saved)
            assert file_sha('/state/zuno-user/a4-personal.txt')==data['personal_sha256']
            data['icon_restored_on_reinstall']=True
        finally:
            capture('final')
            (evidence/'service.log').write_text(cmd('journalctl -b -u "zuno-apk@*" -u "zuno-windows@*" -u zuno-android-settings.service -o cat --no-pager | tail -55',check=False,timeout=60)+'\n')
    desktop['run'](arch,base,overlay,evidence,image_format='qcow2',authorization=exercise,expected_slot=slot,
                   profile_disks=[(pack,profile,True)],qa_share=media,
                   memory_mib=(4096 if arch=='amd64' else 3072) if android else 1536,
                   equivalent_screens=[('launcher-before', 'after-cancel', 'launcher-reinstalled', 'final'),
                                       ('launcher-after', 'launcher-refreshed'),
                                       ('review-default', 'review-confirm') if choice=='keep' else ()],
                   vcpus=4 if android and arch=='amd64' else 2,shutdown_via_console=True)
    (evidence/'receipt.json').write_text(json.dumps(data,indent=2)+'\n')
    print('A4_UNINSTALL_PASS',arch,app,choice,flush=True)

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('arch',choices=('amd64','arm64'))
    parser.add_argument('app',choices=('notepad','7zip'))
    parser.add_argument('choice',choices=('keep','delete'))
    parser.add_argument('attempt',type=int)
    parser.add_argument('--signed',action='store_true',help='Boot the slot installed by the signed A4 update')
    run(**vars(parser.parse_args()))
