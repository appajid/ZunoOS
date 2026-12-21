"""Qualify Drawing through Applications across two cold boots, using a hand-drawn Z."""
import argparse
import base64
import hashlib
import io
import json
import re
import runpy
import subprocess
import tempfile
import time
from pathlib import Path

from PIL import Image, ImageChops
from test_desktop import chord, move

scripts = Path(__file__).resolve().parent
native = runpy.run_path(str(scripts / 'test-native-editor.py'))
build = native['BUILD']
out = build / 'native-drawing-r1' / 'revision-2'
sha = native['sha']
until = native['check_until']
unit = 'zuno-drawing.service'
package = '/state/zuno-native/drawing.squashfs'


def contains_mark(image):
    """Look for both horizontal strokes and the descending diagonal of the red Z."""
    r, g, b = image.convert('RGB').split()
    red = ImageChops.multiply(r.point(lambda v: 255 if v > 125 else 0),
                              ImageChops.lighter(g,b).point(lambda v: 255 if v < 80 else 0))
    data, width, height = red.tobytes(), *red.size
    for y in range(height):
        for bar in re.finditer(b'\xff{35,}', data[y*width:(y+1)*width]):
            span = bar.end()-bar.start()
            dy = round(span*0.65)
            if y+dy+3 >= height:
                continue
            def present(x, yy):
                return red.crop((x-4, yy-4, x+5, yy+5)).getbbox() is not None
            if all(present(bar.start()+round(span*x),y+round(dy*h))
                   for x,h in ((.1,1),(.5,1),(.9,1),(.25,.75),(.5,.5),(.75,.25))):
                return True
    return False


def run(arch, phase, attempt, *, transition=None):
    folder = out / arch
    first = phase == 'install'
    evidence = folder / f'{phase}-{attempt}'
    accepted = folder / f'{phase}-accepted.json'
    slot,version='A','1.3.6'
    if transition:
        evidence=transition['evidence']
        slot,version=transition['slot'],transition['version']
        accepted=evidence.parent/f'{phase}-accepted.json'
    if accepted.exists() or evidence.exists():
        raise FileExistsError(accepted if accepted.exists() else evidence)
    root, pack = folder/'root.squashfs', folder/'drawing.squashfs'
    if transition: root=transition['root']
    root_hash, pack_hash = sha(root), sha(pack)
    if slot=='A': assert root_hash == (folder/'root.sha256').read_text().split()[0]
    assert pack_hash == (folder/'drawing.sha256').read_text().split()[0]
    if first:
        parent = (build/'native-abiword-r1'/arch/'r1-reopen.json').resolve(strict=True).parent.with_suffix('.qcow2')
        base = folder/'slot-a.qcow2'
        if not base.exists():
            with tempfile.TemporaryDirectory(dir=folder) as temp, tempfile.TemporaryDirectory() as scratch:
                child=Path(temp)/'base.qcow2'
                subprocess.run(['qemu-img','create','-q','-f','qcow2','-F','qcow2','-b',parent,child],check=True)
                child.chmod(0o600)
                runpy.run_path(str(scripts/'run-rc2-version.py'))['write_root_slot'](
                    build/'notepad-ab-persistence-r1'/arch/'baseline.raw',root,child,Path(scratch),'A')
                child.rename(base)
    else:
        install=(folder/'install-accepted.json').resolve(strict=True)
        prior=json.loads(install.read_bytes())
        base=install.parent.with_suffix('.qcow2')
    if transition: base=transition['base']
    doc=f'/state/zuno-user/sketch-{arch}.png'
    result=dict(architecture=arch,phase=phase,document=doc,root_sha256=root_hash,package_sha256=pack_hash)
    if transition: result.update(slot=slot,version=version,disk=evidence.with_suffix('.qcow2').name)
    def exercise(stage,q,log,action,wait,login,capture,send,type_text):
        cmd=native['QA']['serial_command'](log,send,q.process)
        def exists(path):
            return cmd('test -f '+path+' && echo yes',check=False)=='yes'
        def pid():
            return cmd("for p in $(cat /sys/fs/cgroup/system.slice/zuno-drawing.service/cgroup.procs 2>/dev/null); do if tr '\\0' '\\n' < /proc/$p/cmdline | grep -Fxq /usr/bin/drawing; then case $(readlink /proc/$p/exe) in /usr/bin/python*) echo $p; break;; esac; fi; done")
        def click(x,y):
            move(q,0,0)
            time.sleep(.15)
            q.click(x,y)
        if stage=='greeter':
            wait('root@zunoos:/#')
            action('DRAWING_QA_READY',lambda:send("stty -echo; echo DRAWING_QA_''READY"))
            assert cmd('cat /usr/lib/zunoos/system-version')==version
            assert 'rauc.slot='+slot in cmd('cat /proc/cmdline').split()
            part=4 if slot=='A' else 5
            assert cmd(f'head -c {root.stat().st_size} /dev/vda{part} | sha256sum',timeout=450).split()[0]==root_hash
            assert cmd('findmnt -nro SOURCE -T /state/zuno-user')=='/dev/mapper/zuno-state'
            if phase=='automatic':
                trial_size = transition['trial_root'].stat().st_size
                result['retained_b_sha256'] = cmd(f'head -c {trial_size} /dev/vda5 | sha256sum', timeout=450).split()[0]
                assert result['retained_b_sha256'] == transition['trial_root_sha256']
                assert 'systemd.mask=zuno-session.service' not in cmd('cat /proc/cmdline').split()
                assert cmd('systemctl is-active zuno-session.service') == 'active'
                result['grubenv'] = cmd('grub-editenv /boot-state/grub/grubenv list')
                assert {'B_TRY=1', 'A_OK=1', 'A_TRY=0'} <= set(result['grubenv'].splitlines())
            result['boot_id']=cmd('cat /proc/sys/kernel/random/boot_id')
            result['state_uuid']=cmd('blkid -s UUID -o value /dev/mapper/zuno-state')
            if first:
                assert not exists(doc) and not exists(package)
            else:
                assert result['boot_id']!=prior['boot_id'] and result['state_uuid']==prior['state_uuid']
                cmd('test ! -e /dev/disk/by-id/virtio-zuno-drawing')
                assert cmd('sha256sum '+doc).split()[0]==prior['file_sha256']
            return
        def inspect_png():
            raw=base64.b64decode(cmd('base64 -w0 '+doc),validate=True)
            with Image.open(io.BytesIO(raw)) as im:
                assert im.format=='PNG' and contains_mark(im)
                result['image_size']=list(im.size)
                result['pixel_sha256']=hashlib.sha256(im.convert('RGBA').tobytes()).hexdigest()
            result['file_sha256']=hashlib.sha256(raw).hexdigest()
            result['file_bytes']=len(raw)
            if not first:
                assert all(result[k]==prior[k] for k in ('file_sha256','pixel_sha256','image_size'))
        if phase=='stage-update':
            transition['stage_update'](cmd,result)
            inspect_png()
            return
        def file_dialog():
            time.sleep(2)
            chord(q,'ctrl','l')
            time.sleep(.8)
            chord(q,'ctrl','a')
            for ch in doc:
                if ch=='/': q.key('slash')
                else: type_text(ch)
                time.sleep(.05)
            q.key('ret')
        def frame():
            with tempfile.TemporaryDirectory() as temp:
                f=Path(temp)/'screen.ppm'
                q.execute('screendump',{'filename':str(f)})
                with Image.open(f) as im:return im.convert('RGB')
        def canvas():
            return frame().crop((390,305,620,490)).getextrema()==((255,255),)*3
        try:
            marker = 'ZUNO_DESKTOP PAGE id=4'
            expected = log.count(marker.encode()) + 1
            click(613,719)
            try:
                wait(marker, expected, timeout=8)
            except TimeoutError:
                # The first click after login can give the shell pointer focus.
                click(613,719)
                wait(marker, expected)
            if first:
                action('ZUNO_NATIVE_DRAWING install',lambda:click(130,510))
                until(lambda:exists(package),60)
                result['installed_allocated_bytes']=512*int(cmd('stat -c %b '+package))
            assert cmd('sha256sum '+package).split()[0]==pack_hash
            time.sleep(1)
            action('ZUNO_NATIVE_DRAWING launch',lambda:click(130,510))
            until(lambda:pid().isdigit(),60)
            proc=pid()
            comm=cmd(f'cat /proc/{proc}/comm')
            result['interpreter']=cmd(f'readlink /proc/{proc}/exe')
            result['elf_machine']=int(cmd(f'od -An -tu2 -j18 -N2 /proc/{proc}/exe'))
            assert result['elf_machine']=={'amd64':62,'arm64':183}[arch]
            cmd(f'test "$(stat -c %u /proc/{proc})" = "$(id -u zuno)" && grep -zFx GDK_BACKEND=wayland /proc/{proc}/environ >/dev/null')
            if first:
                def intro():
                    words=native['screen_words'](q)
                    return any(w['text'].lower()=='manual?' for w in words) or any(w['text'].lower()=='yes' for w in words)
                until(intro,75)
                q.key('esc')
            until(canvas,50)
            capture('blank-canvas')
            if first:
                points=[(440,355),(560,355),(440,433),(560,433)]
                move(q,*points[0])
                time.sleep(.3)
                def button(down):
                    q.execute('input-send-event',{'events':[{'type':'btn','data':{'down':down,'button':'left'}}]})
                button(True)
                for (x0,y0),(x1,y1) in zip(points,points[1:]):
                    for n in range(1,13):
                        move(q,round(x0+(x1-x0)*n/12),round(y0+(y1-y0)*n/12))
                        time.sleep(.04)
                button(False)
                until(lambda:contains_mark(frame()),12)
                chord(q,'ctrl','s')
                file_dialog()
                until(lambda:exists(doc),30)
            else:
                chord(q,'ctrl','o')
                file_dialog()
            until(lambda:contains_mark(frame()),40)
            capture('saved-image' if first else 'reopened-image')
            inspect_png()
            time.sleep(4)
            result.update(native['idle_memory'](cmd,unit,comm))
            chord(q,'ctrl','q')
            until(lambda:pid()=='',35)
            if phase=='updated':
                cmd('rauc status mark-active other && systemctl stop rauc.service && sync && grub-editenv /boot-state/grub/grubenv list | grep -Fx "ORDER=A B"')
                result['rollback_selected']='A'
            if phase=='reopen':
                action('ZUNO_NATIVE_DRAWING remove',lambda:click(320,510))
                until(lambda:not exists(package),40)
                cmd('test ! -e /usr/bin/drawing && ! mountpoint -q /run/zuno-native/drawing && ! systemctl is-active --quiet '+unit)
                result['after_remove_sha256']=cmd('sha256sum '+doc).split()[0]
                assert result['after_remove_sha256']==prior['file_sha256']
                capture('removed-launcher')
        except Exception:
            capture('failure')
            (evidence/'diagnostic.txt').write_text(cmd('journalctl -b -u zuno-drawing.service -u zuno-drawing-pack.service -n 55 --no-pager',check=False))
            raise
    native['desktop']['run'](arch,base,evidence.with_suffix('.qcow2'),evidence,image_format='qcow2',
                            expected_slot=slot,qa_share=transition.get('share') if transition else None,
                            failed_trial_version=transition.get('failed_trial_version') if transition else None,
                            authorization=exercise,profile_disks=[(pack,'zuno-drawing',True)] if first else (),
                            memory_mib=1536,vcpus=2,shutdown_via_console=True)
    (evidence/'receipt.json').write_text(json.dumps(result,indent=2)+'\n')
    if not transition: accepted.symlink_to(evidence.name+'/receipt.json')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('arch',choices=('amd64','arm64'))
    parser.add_argument('phase',choices=('install','reopen'))
    parser.add_argument('attempt',type=int)
    run(**vars(parser.parse_args()))
