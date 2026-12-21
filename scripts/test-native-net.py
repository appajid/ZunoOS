"""Exercise Net's native game, document and optional-package lifecycle on a QEMU desktop."""
import argparse
import csv
import io
import base64
import hashlib
import json
import runpy
import subprocess
import tempfile
import time
from pathlib import Path

from PIL import Image, ImageFilter
from test_desktop import chord

repo=Path(__file__).resolve().parents[1]
native=runpy.run_path(str(repo/'scripts/test-native-editor.py'))
build=native['BUILD']
out=build/'native-net-r1'
sha=native['sha']
until=native['check_until']
package='/state/zuno-native/net.squashfs'
service='zuno-net.service'


def board(path):
    """Identify the default 5x5 board and read its 100 directional connections."""
    with Image.open(path) as frame:
        image=frame.convert('RGB')
    offset=image.tobytes().find(bytes([255,0,0])*161)
    if offset<0 or offset%3:raise ValueError('Net board border is not visible')
    y,x=divmod(offset//3,image.width)
    assert image.getpixel((x,y+160))==(255,0,0)
    edges=[]
    for row in range(5):
        for col in range(5):
            for dx,dy in ((16,5),(27,16),(16,27),(5,16)):
                pixel=image.getpixel((x+32*col+dx,y+32*row+dy))
                edges.append('1' if min(pixel)<50 else '0')
    return x,y,''.join(edges)


def run(arch,series,phase,*,transition=None):
    first=phase=='install'
    folder=out/arch
    evidence=folder/f'{series}-{phase}'
    slot='A'
    if transition:
        evidence=transition['evidence']
        slot=transition['slot']
    overlay=evidence.with_suffix('.qcow2')
    pack=folder/'net.squashfs'
    root=transition['root'] if transition else folder/'root.squashfs'
    root_sha=sha(root)
    pack_sha=sha(pack)
    if not transition or slot=='A':
        assert root_sha==(folder/'root.sha256').read_text().split()[0]
    assert pack_sha==(folder/'net.sha256').read_text().split()[0]
    filename=f'net-{arch}.sav'
    doc='/state/zuno-user/'+filename
    copy='/state/zuno-user/net-readback.sav'
    data=dict(architecture=arch,phase=phase,package_sha256=pack_sha,root_sha256=root_sha,document=doc)
    if first:
        parent=build/'native-linux-app-r1'/arch/(('r2' if arch=='amd64' else 'r4')+'-reopen.qcow2')
        base=folder/f'{series}-slot.qcow2'
        if base.exists():raise FileExistsError(base)
        subprocess.run(['qemu-img','create','-q','-f','qcow2','-F','qcow2','-b',parent,base],check=True)
        base.chmod(0o600)
        with tempfile.TemporaryDirectory() as scratch:
            runpy.run_path(str(repo/'scripts/run-rc2-version.py'))['write_root_slot'](
                build/'notepad-ab-persistence-r1'/arch/'baseline.raw',root,base,Path(scratch),'A')
    else:
        base=folder/f'{series}-install.qcow2'
        prior=json.loads((folder/f'{series}-install/receipt.json').read_bytes())
        assert prior['package_sha256']==pack_sha
        if slot=='A':assert prior['root_sha256']==root_sha
        if transition:
            base=transition['base']
            data.update(slot=slot,version=transition['version'],disk=overlay.name)
    def exercise(stage,q,log,action,wait,login,capture,send,type_text):
        cmd=native['QA']['serial_command'](log,send,q.process)
        def click(x,y):
            q.execute('input-send-event',{'events':[{'type':'abs','data':{'axis':axis,'value':0}} for axis in ('x','y')]})
            time.sleep(.15)
            q.click(x,y)
        def pid():
            return cmd('for p in $(cat /sys/fs/cgroup/system.slice/zuno-net.service/cgroup.procs 2>/dev/null); do if [ "$(cat /proc/$p/comm 2>/dev/null)" = sgt-net ]; then echo $p; break; fi; done')
        def word(label):
            # Read the GTK surface separately from the dark desktop behind it.
            with tempfile.TemporaryDirectory() as tmp:
                frame=Path(tmp)/'frame.ppm'
                q.execute('screendump',{'filename':str(frame)})
                im=Image.open(frame)
                mask=im.convert('L').point(lambda v:255 if v>190 else 0)
                box=mask.filter(ImageFilter.MinFilter(11)).getbbox()
                if not box:return None
                left,top,right,bottom=box
                left=max(0,left-8); top=max(0,top-8)
                crop=im.crop((left,top,min(im.width,right+8),min(im.height,bottom+8)))
                zoom=crop.resize((crop.width*2,crop.height*2))
                path=Path(tmp)/'window.png'
                zoom.save(path)
                for mode in ('6','11'):
                    tsv=subprocess.check_output(['tesseract',str(path),'stdout','--psm',mode,'tsv'],stderr=subprocess.DEVNULL,text=True)
                    for row in csv.DictReader(io.StringIO(tsv),delimiter='\t'):
                        if row['text'].lower().strip('._…:')==label.lower():
                            return (left+int(row['left'])//2+int(row['width'])//4,
                                    top+int(row['top'])//2+int(row['height'])//4)
            return None
        def game_menu():
            until(lambda:bool(word('Game')),15)
            return word('Game')
        def menu_file(label,path):
            click(*game_menu())
            time.sleep(.5)
            until(lambda:bool(word(label)),10)
            click(*word(label))
            time.sleep(1.8)
            chord(q,'ctrl','l')
            time.sleep(.6)
            chord(q,'ctrl','a')
            for ch in path:
                if ch=='/':q.key('slash')
                else:type_text(ch)
                time.sleep(.035)
            time.sleep(.6)
            q.key('ret')
            time.sleep(1.5)
        def file_sha(path):
            return cmd('sha256sum '+path,check=False).split(' ')[0]
        def exists(path):
            return cmd('test -f '+path+' && echo yes',check=False)=='yes'
        def state_used():
            return int(cmd('df -B1 --output=used /state | tail -1'))
        def available():
            return int(cmd("awk '/^MemAvailable:/ {print $2}' /proc/meminfo"))
        def puzzle(path):
            raw=base64.b64decode(cmd('base64 -w0 '+path),validate=True)
            fields=[]
            for row in raw.splitlines():
                tag,size,value=row.split(b':',2)
                assert len(value)==int(size)
                fields.append((tag.strip().decode(),value.decode()))
            record=dict(fields)
            assert record['GAME']=='Net' and record['DESC'] and int(record['STATEPOS'])>1
            assert any(k=='MOVE' for k,v in fields)
            return [(k,v) for k,v in fields if k not in ('TIME','UI')]
        if stage=='greeter':
            wait('root@zunoos:/#')
            action('NET_QA_READY',lambda:send("stty -echo; echo NET_QA_''READY"))
            part=4 if slot=='A' else 5
            assert cmd(f'head -c {root.stat().st_size} /dev/vda{part} | sha256sum',timeout=450).split()[0]==root_sha
            if transition:
                cmd(f'grep -qw rauc.slot={slot} /proc/cmdline')
                assert cmd('cat /usr/lib/zunoos/system-version')==transition['version']
            if phase=='automatic':
                target=transition['trial_root']
                actual=cmd(f'head -c {target.stat().st_size} /dev/vda5 | sha256sum',timeout=450).split()[0]
                assert actual==transition['trial_root_sha256']
                data['retained_b_sha256']=actual
                assert 'systemd.mask=zuno-session.service' not in cmd('cat /proc/cmdline')
                env=cmd('grub-editenv /boot-state/grub/grubenv list')
                assert {'B_TRY=1','A_OK=1','A_TRY=0'}<=set(env.splitlines())
                data['grubenv']=env
            data['boot_id']=cmd('cat /proc/sys/kernel/random/boot_id')
            data['state_uuid']=cmd('blkid -s UUID -o value /dev/mapper/zuno-state')
            assert cmd('findmnt -nro SOURCE -T /state/zuno-user')=='/dev/mapper/zuno-state'
            cmd('test ! -e /state/zuno-native/mousepad.squashfs && test ! -e /usr/games/sgt-net')
            if first:
                cmd(f'test ! -e {package} && test ! -e {doc} && test ! -e {copy}')
            else:
                assert data['boot_id']!=prior['boot_id'] and data['state_uuid']==prior['state_uuid']
                cmd('test ! -e /dev/disk/by-id/virtio-zuno-net-puzzle')
                assert file_sha(doc)==prior['saved_sha256'] and file_sha(package)==pack_sha
            return
        if phase=='stage-update':
            transition['stage_update'](cmd,data)
            assert file_sha(doc)==prior['saved_sha256']
            data['reopened_sha256']=file_sha(doc)
            return
        try:
            action('ZUNO_DESKTOP PAGE id=4',lambda:click(613,719))
            data['before_launch_available_kib']=available()
            if first:
                data['before_install_state_used_bytes']=state_used()
                action('ZUNO_NATIVE_NET install',lambda:click(523,260))
                until(lambda:exists(package),50)
                assert file_sha(package)==pack_sha
                data['installed_allocated_bytes']=int(cmd('stat -c %b '+package))*512
                data['after_install_state_used_bytes']=state_used()
                time.sleep(1)
            capture('installed-launcher')
            action('ZUNO_NATIVE_NET launch',lambda:click(523,260))
            until(lambda:pid().isdigit(),40)
            process=pid()
            assert cmd(f'readlink /proc/{process}/exe')=='/usr/games/sgt-net'
            data['elf_machine']=int(cmd(f'od -An -tu2 -j18 -N2 /proc/{process}/exe'))
            assert data['elf_machine']=={'amd64':62,'arm64':183}[arch]
            cmd(f'test "$(stat -c %u /proc/{process})" = "$(id -u zuno)" && grep -zFx GDK_BACKEND=wayland /proc/{process}/environ >/dev/null')
            time.sleep(3)
            capture('launched')
            if first:
                x,y=game_menu()
                click(x+64,y+66)
                time.sleep(.5)
                menu_file('Save',doc)
                until(lambda:exists(doc),20)
                state=puzzle(doc)
                data['saved_sha256']=file_sha(doc)
                data['saved_bytes']=int(cmd('stat -c %s '+doc))
                data['puzzle_state']=state
                capture('saved-game')
            else:
                menu_file('Load',doc)
                initial=folder/f'{series}-install'
                saved_edges=board(initial/'saved-game.png')[2]
                assert board(initial/'launched.png')[2]!=saved_edges
                assert board(evidence/'launched.png')[2]!=saved_edges
                with tempfile.TemporaryDirectory() as scratch:
                    frame=Path(scratch)/'screen.ppm'
                    def restored():
                        q.execute('screendump',{'filename':str(frame)})
                        try:return board(frame)[2]==saved_edges
                        except ValueError:return False
                    until(restored,25)
                capture('reopened-game')
                x,y,edges=board(evidence/'reopened-game.png')
                assert edges==saved_edges
                data['loaded_board_edges']=edges
                assert file_sha(doc)==prior['saved_sha256']
                data['reopened_sha256']=file_sha(doc)
                click(x+36,y-60)  # Return keyboard focus to the game after the file chooser.
            time.sleep(4)
            data.update(native['idle_memory'](cmd,service,'sgt-net'))
            data['with_app_available_kib']=available()
            chord(q,'ctrl','q')
            until(lambda:pid()=='',25)
            if phase=='updated':
                cmd('rauc status mark-active other && systemctl stop rauc.service && sync && grub-editenv /boot-state/grub/grubenv list | grep -Fx "ORDER=A B"')
                data['rollback_selected']='A'
            if phase=='reopen':
                action('ZUNO_NATIVE_NET remove',lambda:click(678,260))
                until(lambda:not exists(package),30)
                cmd('test ! -e /usr/games/sgt-net && ! mountpoint -q /run/zuno-puzzles/net && ! systemctl is-active --quiet '+service)
                data['after_remove_sha256']=file_sha(doc)
                assert data['after_remove_sha256']==prior['saved_sha256']
                data['after_remove_state_used_bytes']=state_used()
                capture('removed-launcher')
        except Exception:
            capture('failure')
            (evidence/'diagnostic.txt').write_text(cmd('systemctl status zuno-net.service zuno-net-pack.service zuno-net-package@install.service --no-pager -l | tail -55; journalctl -b -u zuno-net.service --no-pager -n 12',check=False))
            raise
    native['desktop']['run'](arch,base,overlay,evidence,image_format='qcow2',authorization=exercise,expected_slot=slot,
        qa_share=transition.get('share') if transition else None,
        failed_trial_version=transition.get('failed_trial_version') if transition else None,
        profile_disks=[(pack,'zuno-net-puzzle',True)] if first else (),memory_mib=1536,vcpus=2,shutdown_via_console=True)
    (evidence/'receipt.json').write_text(json.dumps(data,indent=2)+'\n')
    print(arch,phase,'PASS',flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('arch',choices=('amd64','arm64'))
    p.add_argument('series')
    p.add_argument('phase',choices=('install','reopen'))
    run(**vars(p.parse_args()))
