"""Install Xarchiver from Applications, save a ZIP and reopen it on a second cold boot."""
import argparse
import base64
import csv
import hashlib
import io
import json
from pathlib import Path
import runpy
import subprocess
import tempfile
import time
import zipfile

from PIL import Image
from test_desktop import chord, move

scripts = Path(__file__).resolve().parent
native = runpy.run_path(str(scripts/'test-native-editor.py'))
build = native['BUILD']
out = build/'native-xarchiver-r1'
sha = native['sha']
until = native['check_until']
package = '/state/zuno-native/xarchiver.squashfs'
service = 'zuno-xarchiver.service'


def base_disk(arch, assets, root):
    source = build/'geany-ab-r1'/arch/'rollback-accepted.json'
    receipt = json.loads(source.read_bytes())
    parent = (source.parents[1]/'artifacts'/arch/receipt['disk']).resolve(strict=True)
    base = assets/'slot-a.qcow2'
    if not base.exists():
        with tempfile.TemporaryDirectory(dir=assets) as tmp, tempfile.TemporaryDirectory() as scratch:
            image = Path(tmp)/'base.qcow2'
            subprocess.run(['qemu-img','create','-q','-f','qcow2','-F','qcow2','-b',parent,image],check=True)
            image.chmod(0o600)
            writer = runpy.run_path(str(scripts/'run-rc2-version.py'))['write_root_slot']
            writer(build/'notepad-ab-persistence-r1'/arch/'baseline.raw',root,image,Path(scratch),'A')
            image.rename(base)
    return base


def run(arch, phase, attempt, *, transition=None):
    assets = (out/'artifacts'/arch).resolve(strict=True)
    folder = out/arch
    folder.mkdir(exist_ok=True)
    name = f'{phase}-{attempt}'
    evidence = folder/name
    disk = assets/(name+'.qcow2')
    slot,version='A','1.3.8'
    if transition:
        evidence=transition['evidence']
        folder=evidence.parent
        disk=transition.get('disk',folder.parent/'artifacts'/arch/(name+'.qcow2')).resolve()
        slot,version=transition['slot'],transition['version']
    accepted = folder/(phase+'-accepted.json')
    if accepted.exists() or evidence.exists() or disk.exists(): raise FileExistsError(name)
    first = phase=='install'
    root,pack = assets/'root.squashfs',assets/'xarchiver.squashfs'
    if transition: root=transition['root']
    root_hash,pack_hash = sha(root),sha(pack)
    if slot=='A': assert root_hash==(assets/'root.sha256').read_text().split()[0]
    assert pack_hash==(assets/'xarchiver.sha256').read_text().split()[0]
    if first:
        base = base_disk(arch,assets,root)
    else:
        prior=json.loads((out/arch/'install-accepted.json').read_bytes())
        base=transition['base'] if transition else assets/prior['disk']
    home='/state/zuno-user/'
    member=f'lantern-{arch}.sh'
    doc=home+'lantern-backup.zip'
    data=dict(architecture=arch,phase=phase,slot=slot,version=version,document=doc,member=member,root_sha256=root_hash,package_sha256=pack_hash,disk=disk.name)
    def exercise(stage,q,log,action,wait,login,capture,send,type_text):
        cmd=native['QA']['serial_command'](log,send,q.process)
        def click(x,y):
            move(q,0,0)
            time.sleep(.15)
            q.click(x,y)
        def exists(path): return cmd('test -f '+path+' && echo yes',check=False)=='yes'
        def digest(path): return cmd('sha256sum '+path).split()[0]
        def pid():
            return cmd('for p in $(cat /sys/fs/cgroup/system.slice/zuno-xarchiver.service/cgroup.procs 2>/dev/null); do [ "$(readlink /proc/$p/exe)" = /usr/bin/xarchiver ] && echo "$p" && break; done; true')
        def words():
            # Enlarge small GTK text for OCR and return coordinates in guest pixels.
            with tempfile.TemporaryDirectory() as scratch:
                ppm=Path(scratch)/'frame.ppm'
                png=Path(scratch)/'frame.png'
                q.execute('screendump',{'filename':str(ppm)})
                with Image.open(ppm) as im:
                    im.resize((im.width*2,im.height*2)).save(png)
                tsv=subprocess.check_output(['tesseract',str(png),'stdout','--psm','11','tsv'],stderr=subprocess.DEVNULL,text=True)
            rows=[r for r in csv.DictReader(io.StringIO(tsv),delimiter='\t') if r['level']=='5']
            for row in rows:
                for key in ('left','top','width','height'):
                    row[key]=int(row[key])//2
            return rows
        def visible(label): return label in ' '.join(w['text'].lower() for w in words())
        def word(label):
            for w in words():
                if w['text'].lower().strip(':_.,')==label:
                    return int(w['left'])+int(w['width'])//2,int(w['top'])+int(w['height'])//2
            return None
        def enter(text):
            for char in text:
                if char=='/': q.key('slash')
                else: type_text(char)
                time.sleep(.05)
        def choose(path):
            chord(q,'ctrl','l')
            time.sleep(.8)
            chord(q,'ctrl','a')
            enter(path)
            q.key('ret')
            time.sleep(1.5)
        def inspect_zip():
            raw=base64.b64decode(cmd('base64 -w0 '+doc),validate=True)
            with zipfile.ZipFile(io.BytesIO(raw)) as archive:
                assert archive.testzip() is None and archive.namelist()==[member]
                payload=archive.read(member)
                assert hashlib.sha256(payload).hexdigest()==data['member_sha256']
                data['member_bytes']=len(payload)
                data['zip_bytes']=len(raw)
                data['saved_sha256']=hashlib.sha256(raw).hexdigest()
        if stage=='greeter':
            wait('root@zunoos:/#')
            action('XA_QA_READY',lambda:send("stty -echo; echo XA_QA_''READY"))
            assert cmd('cat /usr/lib/zunoos/system-version')==version and 'rauc.slot='+slot in cmd('cat /proc/cmdline').split()
            assert cmd(f'head -c {root.stat().st_size} /dev/vda{4 if slot=="A" else 5} | sha256sum',timeout=450).split()[0]==root_hash
            assert cmd('findmnt -nro SOURCE -T /state/zuno-user')=='/dev/mapper/zuno-state'
            if phase=='automatic':
                size=transition['trial_root'].stat().st_size
                data['retained_b_sha256']=cmd(f'head -c {size} /dev/vda5 | sha256sum',timeout=450).split()[0]
                assert data['retained_b_sha256']==transition['trial_root_sha256']
                assert 'systemd.mask=zuno-session.service' not in cmd('cat /proc/cmdline').split()
                assert cmd('systemctl is-active zuno-session.service')=='active'
                data['grubenv']=cmd('grub-editenv /boot-state/grub/grubenv list')
                assert {'B_TRY=1','A_OK=1','A_TRY=0'}<=set(data['grubenv'].splitlines())
            data['boot_id']=cmd('cat /proc/sys/kernel/random/boot_id')
            data['state_uuid']=cmd('blkid -s UUID -o value /dev/mapper/zuno-state')
            data['member_sha256']=digest(home+member)
            saved=json.loads((build/'native-geany-r1'/arch/'install-accepted.json').read_bytes())
            assert data['member_sha256']==saved['saved_sha256']
            if first:
                assert not exists(package) and not exists(doc)
            else:
                assert data['boot_id']!=prior['boot_id'] and data['state_uuid']==prior['state_uuid']
                assert digest(doc)==prior['saved_sha256'] and digest(package)==pack_hash
                cmd('test ! -e /dev/disk/by-id/virtio-zuno-xarchiver')
            return
        if phase=='stage-update':
            transition['stage_update'](cmd,data)
            inspect_zip()
            assert data['saved_sha256']==prior['saved_sha256']
            return
        try:
            marker='ZUNO_DESKTOP PAGE id=4'
            count=log.count(marker.encode())+1
            click(613,719)
            try: wait(marker,count,timeout=8)
            except TimeoutError:
                click(613,719)
                wait(marker,count)
            if first:
                action('ZUNO_NATIVE_XARCHIVER install',lambda:click(130,560))
                until(lambda:exists(package),60)
                assert digest(package)==pack_hash
                data['installed_allocated_bytes']=512*int(cmd('stat -c %b '+package))
                data['package_bytes']=pack.stat().st_size
                time.sleep(1)
            capture('installed-launcher')
            action('ZUNO_NATIVE_XARCHIVER launch',lambda:click(130,560))
            until(lambda:pid().isdigit(),60)
            process=pid()
            data['elf_machine']=int(cmd(f'od -An -tu2 -j18 -N2 /proc/{process}/exe'))
            assert data['elf_machine']=={'amd64':62,'arm64':183}[arch]
            cmd(f'test "$(stat -c %u /proc/{process})" = "$(id -u zuno)" && grep -zFx GDK_BACKEND=wayland /proc/{process}/environ >/dev/null')
            until(lambda:word('action') and visible('xarchiver'),60)
            capture('launched')
            menu_x,menu_y=word('action')
            if first:
                chord(q,'ctrl','n')
                until(lambda:visible('create a new archive'),30)
                # GTK starts in the Name field. Select the archive format by keyboard,
                # including at resolutions where the bottom of the dialog is clipped.
                for _ in range(4): chord(q,'shift','tab')
                q.key('end')
                until(lambda:word('zip'),12)
                x,y=word('name')
                click(x+140,y)
                chord(q,'ctrl','a')
                enter(Path(doc).name)
                q.key('ret')
                time.sleep(2)
                capture('new-archive')
                click(menu_x+180,menu_y+36)
                until(lambda:visible('add files') and word('program'),30)
                # The script is the only Program in this guest's recent files.
                x,y=word('program')
                click(max(40,x-200),y)
                buttons=[w for w in words() if w['text'].lower()=='add']
                button=max(buttons,key=lambda w:w['top'])
                click(button['left']+button['width']//2,button['top']+button['height']//2)
                until(lambda:exists(doc),35)
            else:
                chord(q,'ctrl','o')
                until(lambda:visible('open an archive'),30)
                choose(doc)
            until(lambda:visible(member),45)
            capture('saved-archive' if first else 'reopened-archive')
            inspect_zip()
            if not first: assert data['saved_sha256']==prior['saved_sha256']
            time.sleep(4)
            data.update(native['idle_memory'](cmd,service,'xarchiver'))
            chord(q,'ctrl','q')
            until(lambda:not pid(),35)
            if phase=='updated':
                cmd('rauc status mark-active other && systemctl stop rauc.service && sync && grub-editenv /boot-state/grub/grubenv list | grep -Fx "ORDER=A B"')
                data['rollback_selected']='A'
            if phase=='reopen':
                action('ZUNO_NATIVE_XARCHIVER remove',lambda:click(320,560))
                until(lambda:not exists(package),40)
                cmd('test ! -e /usr/bin/xarchiver && ! mountpoint -q /run/zuno-native/xarchiver && ! systemctl is-active --quiet '+service)
                data['after_remove_sha256']=digest(doc)
                assert data['after_remove_sha256']==prior['saved_sha256']
                inspect_zip()
                capture('removed-launcher')
        except Exception:
            capture('failure')
            (evidence/'diagnostic.txt').write_text(cmd('journalctl -b -u zuno-xarchiver.service -u zuno-xarchiver-pack.service --no-pager -n 45',check=False))
            raise
    native['desktop']['run'](arch,base,disk,evidence,image_format='qcow2',authorization=exercise,
                            expected_slot=slot,qa_share=transition.get('share') if transition else None,
                            failed_trial_version=transition.get('failed_trial_version') if transition else None,
                            profile_disks=[(pack,'zuno-xarchiver',True)] if first else (),
                            memory_mib=1536,vcpus=2,shutdown_via_console=True)
    (evidence/'receipt.json').write_text(json.dumps(data,indent=2)+'\n')
    if not transition: accepted.symlink_to(evidence.name+'/receipt.json')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('arch',choices=('amd64','arm64'))
    p.add_argument('phase',choices=('install','reopen'))
    p.add_argument('attempt',type=int)
    run(**vars(p.parse_args()))
