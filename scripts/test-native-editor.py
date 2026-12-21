"""Qualify the optional Debian Mousepad editor through Applications on two cold boots."""
import argparse
import csv
import io
import hashlib
import json
import runpy
import statistics
import subprocess
import tempfile
import time
from pathlib import Path

from test_desktop import chord

ROOT = Path(__file__).resolve().parents[1]
BUILD = (ROOT/'build').resolve()
OUT = BUILD/'native-linux-app-r1'
QA = runpy.run_path(str(ROOT/'scripts/test-third-party-apk.py'))
desktop = QA['DESKTOP']
UNIT = 'zuno-mousepad.service'
PACKAGE = '/state/zuno-native/mousepad.squashfs'
PERSONAL = '/state/zuno-user'
sha = desktop['sha']


def check_until(check, seconds=25):
    end = time.monotonic() + seconds
    while not check():
        if time.monotonic() >= end:
            raise TimeoutError('Guest condition did not become true')
        time.sleep(.5)


def screen_words(q):
    with tempfile.TemporaryDirectory() as tmp:
        frame=Path(tmp)/'desktop.ppm'
        q.execute('screendump',{'filename':str(frame)})
        ocr=subprocess.run(['tesseract',str(frame),'stdout','--psm','11','tsv'],
                           stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True,check=True)
    return [row for row in csv.DictReader(io.StringIO(ocr.stdout),delimiter='\t') if row['level']=='5']
def open_saved_document(q, doc, enter):
    chord(q,'ctrl','o')
    check_until(lambda:any(row['text'].lower()=='open' and int(row['top'])<80 for row in screen_words(q)))
    # GTK populates Recent asynchronously. An explicit path avoids selecting a row that moves.
    time.sleep(1)
    chord(q,'ctrl','l')
    time.sleep(1.2)
    chord(q,'ctrl','a')
    for char in doc:
        enter(char)
        time.sleep(.075)
    def path_visible():
        top=''.join(row['text'].lower() for row in screen_words(q) if int(row['top'])<100)
        return 'mousepad-' in top and '.txt' in top
    check_until(path_visible)
    time.sleep(.5)
    q.key('ret')
    check_until(lambda:'native document' in ' '.join(row['text'].lower() for row in screen_words(q)))


def idle_memory(cmd, unit, process_name):
    data={}
    cg=cmd('systemctl show -p ControlGroup --value '+unit)
    assert cg.startswith('/system.slice/')
    sampler=f"""for p in $(cat /sys/fs/cgroup{cg}/cgroup.procs); do
    test -r /proc/$p/smaps_rollup || continue
    awk -v n="$(cat /proc/$p/comm)" -v pid="$p" '/^Rss:/{{r=$2}} /^Pss:/{{print pid,n,r,$2}}' /proc/$p/smaps_rollup
    done"""
    samples=[]
    for i in range(5):
        rows=[line.split() for line in cmd(sampler).splitlines()]
        assert any(r[1]==process_name for r in rows)
        samples.append([dict(pid=int(p),name=n,rss_kib=int(r),pss_kib=int(s)) for p,n,r,s in rows])
        if i!=4: time.sleep(2)
    data['idle_samples']=samples
    data['idle_group_pss_kib']=statistics.median(sum(p['pss_kib'] for p in row) for row in samples)
    data['idle_group_rss_kib']=statistics.median(sum(p['rss_kib'] for p in row) for row in samples)
    return data


def run(arch, series, phase):
    folder = OUT/arch
    evidence = folder/f'{series}-{phase}'
    overlay = evidence.with_suffix('.qcow2')
    root = folder/'root.squashfs'
    pack = folder/'mousepad.squashfs'
    check_until(lambda:(folder/'root.sha256').is_file() and (folder/'root.sha256').stat().st_size>=64,30)
    root_hash = (folder/'root.sha256').read_text().split()[0]
    pack_hash = (folder/'mousepad.sha256').read_text().split()[0]
    assert sha(root) == root_hash and sha(pack) == pack_hash
    file_name = f'mousepad-{arch}.txt'
    doc = f'{PERSONAL}/{file_name}'
    text = f'ZunoOS native document {arch}'
    suffix = ' reopened'
    digest = lambda s: hashlib.sha256(s.encode()).hexdigest()
    data = dict(architecture=arch, phase=phase, root_sha256=root_hash, package_sha256=pack_hash,
                package_bytes=pack.stat().st_size, document=doc, app='Mousepad 0.6.3-1')
    first = phase == 'install'
    if first:
        parent = BUILD/'guided-apk-r1'/arch/'pad-4.qcow2'
        base = folder/f'{series}-slot.qcow2'
        if base.exists(): raise FileExistsError(base)
        subprocess.run(['qemu-img','create','-q','-f','qcow2','-F','qcow2','-b',parent,base],check=True)
        base.chmod(0o600)
        with tempfile.TemporaryDirectory() as tmp:
            runpy.run_path(str(ROOT/'scripts/run-rc2-version.py'))['write_root_slot'](
                BUILD/'notepad-ab-persistence-r1'/arch/'baseline.raw',root,base,Path(tmp),'A')
    else:
        base = folder/f'{series}-install.qcow2'
        prior = json.loads((folder/f'{series}-install/pass.json').read_text())
        assert base.is_file() and prior['package_sha256']==pack_hash and prior['root_sha256']==root_hash

    def exercise(stage,q,log,action,wait,login,capture,send,type_text):
        cmd = QA['serial_command'](log,send,q.process)
        def click(x,y):
            q.execute('input-send-event',{'events':[{'type':'abs','data':{'axis':'x','value':0}},{'type':'abs','data':{'axis':'y','value':0}}]})
            time.sleep(.15)
            q.click(x,y)
        def enter(value):
            for ch in value:
                if ch == '/': q.key('slash')
                else: type_text(ch)
        def mousepad_pid():
            return cmd('for p in $(cat /sys/fs/cgroup/system.slice/zuno-mousepad.service/cgroup.procs 2>/dev/null); do if [ "$(cat /proc/$p/comm 2>/dev/null)" = mousepad ]; then echo $p; break; fi; done')
        def ram():
            return int(cmd("awk '/^MemAvailable:/ {print $2}' /proc/meminfo"))
        def used():
            return int(cmd("df -B1 --output=used /state | tail -1"))
        def file_hash():
            return cmd('sha256sum '+doc,check=False).split(' ')[0]
        if stage=='greeter':
            wait('root@zunoos:/#')
            action('NATIVE_QA_READY',lambda:send("stty -echo; echo NATIVE_QA_''READY"))
            assert cmd(f'head -c {root.stat().st_size} /dev/vda4 | sha256sum',timeout=450).split()[0]==root_hash
            data['boot_id']=cmd('cat /proc/sys/kernel/random/boot_id')
            data['state_uuid']=cmd('blkid -s UUID -o value /dev/mapper/zuno-state')
            assert cmd('findmnt -nro SOURCE -T '+PERSONAL)=='/dev/mapper/zuno-state'
            if first:
                cmd(f'test ! -e {PACKAGE} && test ! -e {doc} && test ! -e /usr/bin/mousepad')
            else:
                assert data['boot_id']!=prior['boot_id'] and data['state_uuid']==prior['state_uuid']
                cmd('test ! -e /dev/disk/by-id/virtio-zuno-native-editor')
                assert file_hash()==prior['saved_sha256']
                assert cmd('sha256sum '+PACKAGE).split()[0]==pack_hash
            return
        try:
            action('ZUNO_DESKTOP PAGE id=4',lambda:click(613,719))
            cmd('! systemctl is-active --quiet zuno-android-settings.service && ! systemctl is-active --quiet zuno-windows@launch.service && ! systemctl is-active --quiet zuno-mousepad.service')
            data['before_launch_available_kib']=ram()
            if first:
                data['before_install_state_used_bytes']=used()
                action('ZUNO_NATIVE_MOUSEPAD install',lambda:click(135,260))
                check_until(lambda:cmd('test -f '+PACKAGE+' && echo yes',check=False)=='yes',60)
                assert cmd('sha256sum '+PACKAGE).split()[0]==pack_hash
                data['installed_allocated_bytes']=512*int(cmd("stat -c %b "+PACKAGE))
                data['after_install_state_used_bytes']=used()
                time.sleep(1)
            capture('installed-launcher')
            action('ZUNO_NATIVE_MOUSEPAD launch',lambda:click(135,260))
            check_until(lambda:mousepad_pid().isdigit(),40)
            pid=mousepad_pid()
            data['elf_machine']=int(cmd(f'od -An -tu2 -j18 -N2 /proc/{pid}/exe'))
            assert data['elf_machine']=={'amd64':62,'arm64':183}[arch]
            data['app_version']=cmd(f"nsenter -t {pid} -m -- runuser -u zuno -- env XDG_RUNTIME_DIR=/run/zuno WAYLAND_DISPLAY=wayland-0 GDK_BACKEND=wayland GSETTINGS_BACKEND=keyfile HOME=/state/zuno-user /usr/bin/mousepad --version | head -1")
            data['package_uid']=int(cmd(f"stat -c %u /proc/{pid}"))
            assert data['package_uid']==int(cmd("id -u zuno"))
            cmd(f"grep -zFx 'GDK_BACKEND=wayland' /proc/{pid}/environ >/dev/null")
            time.sleep(4)
            if first:
                type_text(text)
                chord(q,'ctrl','s'); time.sleep(1.5)
                chord(q,'ctrl','l'); time.sleep(.3)
                chord(q,'ctrl','a'); enter(doc); q.key('ret'); time.sleep(.7)
                check_until(lambda: file_hash() in (digest(text),digest(text+'\n')),18)
                data['saved_sha256']=file_hash()
                data['saved_bytes']=int(cmd('stat -c %s '+doc))
                capture('saved-document')
            else:
                open_saved_document(q, doc, enter)
                capture('reopened-document')
                # Edit the first line in the GUI; matching the full file proves the old text loaded.
                chord(q,'ctrl','home'); q.key('end'); type_text(suffix)
                chord(q,'ctrl','s')
                check_until(lambda:file_hash() in (digest(text+suffix),digest(text+suffix+'\n')),18)
                data['edited_sha256']=file_hash()
                for _ in suffix: q.key('backspace')
                chord(q,'ctrl','s')
                check_until(lambda:file_hash()==prior['saved_sha256'],15)
                data['restored_sha256']=file_hash()
            time.sleep(4)
            data.update(idle_memory(cmd,UNIT,'mousepad'))
            data['with_app_available_kib']=ram()
            chord(q,'ctrl','q')
            check_until(lambda:mousepad_pid()=='')
            if not first:
                before=file_hash()
                action('ZUNO_NATIVE_MOUSEPAD remove',lambda:click(340,260))
                check_until(lambda:cmd('test ! -e '+PACKAGE+' && echo yes',check=False)=='yes',35)
                assert file_hash()==before==data['restored_sha256']==prior['saved_sha256']
                cmd('test ! -e /usr/bin/mousepad && ! mountpoint -q /run/mousepad && ! systemctl is-active --quiet '+UNIT)
                data['after_remove_sha256']=before
                data['after_remove_state_used_bytes']=used()
                data['after_remove_available_kib']=ram()
                capture('removed-launcher')
        except Exception:
            capture('failure')
            (evidence/'diagnostic.txt').write_text(cmd("systemctl status zuno-mousepad.service zuno-mousepad-pack.service zuno-native-editor@install.service --no-pager -l | tail -65; journalctl -b -u zuno-mousepad.service --no-pager -n 22",check=False)+'\n')
            raise
    desktop['run'](arch,base,overlay,evidence,authorization=exercise,image_format='qcow2',
                   profile_disks=[(pack,'zuno-native-editor',True)] if first else (),
                   memory_mib=1536,vcpus=2,shutdown_via_console=True)
    (evidence/'pass.json').write_text(json.dumps(data,indent=2)+'\n')
    print('NATIVE_EDITOR_PASS',arch,phase,flush=True)

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('arch',choices=['amd64','arm64'])
    parser.add_argument('series')
    parser.add_argument('phase',choices=['install','reopen'])
    run(**vars(parser.parse_args()))
