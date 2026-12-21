"""Drive the Files installer and Applications entry through the real x86-64 desktop."""
import argparse
import json
from pathlib import Path
import runpy
import subprocess
import tempfile
import time

from test_desktop import chord

ROOT = Path(__file__).resolve().parents[1]
BUILD = (ROOT/'build').resolve()
OUT = BUILD/'guided-7zip-r1'
QA = runpy.run_path(str(ROOT/'scripts/test-third-party-apk.py'))
desktop = QA['DESKTOP']
stock = BUILD/'android-systemui-after-rollback-r1/patched-r2'
pack = BUILD/'desktop-app-integration-r1/r11/amd64/windows.squashfs'
digest = json.loads((ROOT/'config/windows/app.lock.json').read_text())['sha256']
appdir = '/state/zuno-windows/prefix/drive_c/7-Zip'
personal = '/state/zuno-user'
exe = '7z2606-x64.exe'


def run(label, phase, parent=None):
    root=OUT/'amd64/root.squashfs'
    base=OUT/(label+'-slot.qcow2')
    target=OUT/(label+'.qcow2')
    evidence=OUT/label
    if target.exists() or evidence.exists(): raise FileExistsError(label)
    if phase=='install':
        parent=stock/'embedded-trials/amd64/failure.qcow2'
        subprocess.run(['qemu-img','create','-q','-f','qcow2','-F','qcow2','-b',str(parent.resolve()),base],check=True)
        base.chmod(0o600)
        with tempfile.TemporaryDirectory() as scratch:
            runpy.run_path(str(ROOT/'scripts/run-rc2-version.py'))['write_root_slot'](
                BUILD/'notepad-ab-persistence-r1/amd64/baseline.raw',root,base,Path(scratch),'A')
    else: base=Path(parent).resolve(strict=True)
    receipt={'arch':'x86-64','phase':phase,'installer_sha256':digest,'root_sha256':desktop['sha'](root)}
    def exercise(when,q,log,action,wait,login,capture,send,type_text):
        cmd=QA['serial_command'](log,send)
        if when=='greeter':
            wait('root@zunoos:/#')
            action('GUIDED_TEST_CONSOLE',lambda:send("stty -echo; echo GUIDED_TEST_''CONSOLE"))
            assert cmd(f'head -c {root.stat().st_size} /dev/vda4 | sha256sum',timeout=420).split()[0]==receipt['root_sha256']
            if phase=='install':
                cmd("mkdir -p /run/guided-fixtures && mount -t 9p -o ro,trans=virtio,version=9p2000.L rc2-qa /run/guided-fixtures")
                cmd(f'test ! -e {appdir}/7zFM.exe && install -o zuno -m600 /run/guided-fixtures/{exe} {personal}/{exe} && install -o zuno -m600 /run/guided-fixtures/{exe} {personal}/changed.exe && printf X | dd of={personal}/changed.exe bs=1 seek=200 conv=notrunc status=none')
            else: cmd(f'test ! -e {personal}/{exe} && test -f {appdir}/7zFM.exe')
            return
        def point_origin():
            q.execute('input-send-event',{'events':[{'type':'abs','data':{'axis':'x','value':0}},{'type':'abs','data':{'axis':'y','value':0}}]})
            time.sleep(.18)
        def click(x,y):
            point_origin()
            q.click(x,y)
        def double_click():
            point_origin()
            q.execute('input-send-event',{'events':[{'type':'abs','data':{'axis':'x','value':round(100*32767/1023)}},{'type':'abs','data':{'axis':'y','value':round(148*32767/767)}}]})
            time.sleep(.15)
            for down in (True,False,True,False):
                q.execute('input-send-event',{'events':[{'type':'btn','data':{'button':'left','down':down}}]})
                time.sleep(.13)
        def event(marker, gesture, timeout=15):
            count=log.count(marker.encode())
            gesture()
            wait(marker,count+1,timeout=timeout)
        def filter_files(word):
            chord(q,'ctrl','f')
            type_text(word)
            wait('matches=1')
            q.key('ret')
        try:
            receipt['shell_guest']=cmd('for f in /proc/[0-9]*/comm; do read n < "$f" 2>/dev/null && test "$n" = zuno-shell || continue; sha256sum "${f%/comm}/exe" /usr/lib/zunoos/zuno-shell; break; done')
            (evidence/'running-shell.txt').write_text(receipt['shell_guest']+'\n')
            if phase=='install':
                event('ZUNO_DESKTOP PAGE id=1',lambda:click(405,719))
                filter_files('changed')
                event('ZUNO_GUIDED UNSUPPORTED',double_click)
                assert cmd('test ! -e /run/zuno-7zip-inbox/installer.exe && test ! -e /state/zuno-windows/.installed')==''
                chord(q,'ctrl','f')
                q.key('esc')
                filter_files('7z2606')
                event('ZUNO_GUIDED REVIEW',double_click)
                capture('installer-review')
                click(282,263)
                cmd('test ! -e /run/zuno-7zip-inbox/installer.exe && test ! -e /state/zuno-windows/.installed')
                event('ZUNO_GUIDED REVIEW',double_click)
                action('ZUNO_GUIDED CONFIRMED',lambda:click(112,260))
                cmd('for i in $(seq 1 220); do test -f /state/zuno-windows/.installed && exit 0; systemctl is-failed --quiet zuno-windows@guided.service && exit 1; sleep 1; done; exit 1',timeout=265)
                wait('ZUNO_WINDOWS INSTALLED',timeout=20)
                wait('ZUNO_GUIDED INSTALLED',timeout=45)
                capture('installed')
                assert cmd('sha256sum /state/zuno-windows/prefix/drive_c/install/7z2606-x64.exe').split()[0]==digest
                cmd(f'rm {personal}/{exe} {personal}/changed.exe && test ! -e /run/zuno-7zip-inbox/installer.exe')
                action('ZUNO_DESKTOP PAGE id=4',lambda:click(113,259))
            else:
                action('ZUNO_DESKTOP PAGE id=4',lambda:click(613,719))
            time.sleep(2)
            capture('application-launcher')
            action('ZUNO_GUIDED ICON',lambda:click(248,208))
            wait('ZUNO_WINDOWS LAUNCH',timeout=60)
            cmd('for i in $(seq 1 90); do for f in /proc/[0-9]*/comm; do read n < "$f" 2>/dev/null && test "$n" = 7zFM.exe && grep -q winewayland.drv "${f%/comm}/maps" && grep -Eq "^Uid:[[:space:]]+992[[:space:]]" "${f%/comm}/status" && exit 0; done; sleep 1; done; exit 1',timeout=110)
            time.sleep(2)
            capture('7zip-file-manager')
            receipt['app_sha256']=cmd(f'sha256sum {appdir}/7zFM.exe').split()[0]
            receipt['process']=cmd('for f in /proc/[0-9]*/comm; do read n < "$f" 2>/dev/null && test "$n" = 7zFM.exe || continue; grep -E "^(Name|Uid):" "${f%/comm}/status"; break; done').strip()
            (evidence/'wine-service.log').write_text(cmd('journalctl -b -u zuno-windows@guided -u zuno-windows@launch --no-pager -o cat | tail -25')+'\n')
            cmd('systemctl stop zuno-windows@launch.service && sync')
        except Exception:
            capture('failure')
            (evidence/'diagnostic.txt').write_text(cmd('systemctl status --no-pager zuno-windows@guided.service zuno-windows@launch.service zuno-windows-pack.service; journalctl -b -u zuno-windows@guided -u zuno-windows@launch --no-pager -o cat | tail -50; ls -lad /state/zuno-windows /run/zuno-7zip-inbox /run/zuno-7zip-inbox/*',check=False,timeout=60))
            raise
    desktop['run']('amd64',base,target,evidence,image_format='qcow2',authorization=exercise,
                   qa_share=OUT/'fixtures',profile_disks=[(pack,'zuno-winprofile',True)],memory_mib=1536,shutdown_via_console=True)
    (evidence/'pass.json').write_text(json.dumps(receipt,indent=2)+'\n')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('label');p.add_argument('phase',choices=['install','reboot']);p.add_argument('--parent')
    run(**vars(p.parse_args()))
