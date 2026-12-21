"""Qualify Geany's Applications entry and a saved shell script on two real guest boots."""
import argparse
import hashlib
import json
from pathlib import Path
import runpy
import subprocess
import tempfile
import time

from test_desktop import chord, move

scripts = Path(__file__).resolve().parent
native = runpy.run_path(str(scripts / 'test-native-editor.py'))
build = native['BUILD']
out = build / 'native-geany-r1'
sha = native['sha']
until = native['check_until']
unit = 'zuno-geany.service'
package = '/state/zuno-native/geany.squashfs'
program = '# copper lantern\nexpr 617 + 7'


def run(arch, phase, attempt, *, transition=None):
    assets = (out / 'artifacts' / arch).resolve(strict=True)
    folder = out / arch
    folder.mkdir(exist_ok=True)
    name = f'{phase}-{attempt}'
    evidence = folder / name
    disk = assets / f'{name}.qcow2'
    slot, version = 'A', '1.3.7'
    if transition:
        evidence = transition['evidence']
        folder = evidence.parent
        disk = transition.get('disk',folder.parent/'artifacts'/arch/f'{name}.qcow2').resolve()
        slot, version = transition['slot'], transition['version']
    accepted = folder / f'{phase}-accepted.json'
    first = phase == 'install'
    if accepted.exists() or evidence.exists() or disk.exists():
        raise FileExistsError(f'Qualification or attempt exists for {arch} {phase}')
    root = transition['root'] if transition else assets / 'root.squashfs'
    pack = assets / 'geany.squashfs'
    root_hash, pack_hash = sha(root), sha(pack)
    assert pack_hash == (assets/'geany.sha256').read_text().split()[0]
    if slot=='A': assert root_hash == (assets/'root.sha256').read_text().split()[0]
    if first:
        source = build / 'drawing-ab-r1' / arch / 'rollback-accepted.json'
        parent = source.resolve(strict=True).parent.with_suffix('.qcow2')
        base = assets / 'slot-a.qcow2'
        if not base.exists():
            with tempfile.TemporaryDirectory(dir=assets) as work, tempfile.TemporaryDirectory() as scratch:
                image = Path(work) / 'base.qcow2'
                subprocess.run(['qemu-img','create','-q','-f','qcow2','-F','qcow2','-b',parent,image], check=True)
                image.chmod(0o600)
                writer = runpy.run_path(str(scripts / 'run-rc2-version.py'))['write_root_slot']
                writer(build/'notepad-ab-persistence-r1'/arch/'baseline.raw', root, image, Path(scratch), 'A')
                image.rename(base)
    else:
        prior = json.loads((out / arch / 'install-accepted.json').read_bytes())
        base = transition['base'] if transition else assets / prior['disk']
    doc = f'/state/zuno-user/lantern-{arch}.sh'
    data = dict(architecture=arch, phase=phase, document=doc, root_sha256=root_hash,
                package_sha256=pack_hash, disk=disk.name, slot=slot, version=version)
    def exercise(stage,q,log,action,wait,login,capture,send,type_text):
        cmd = native['QA']['serial_command'](log,send,q.process)
        def click(x,y):
            move(q,0,0)
            time.sleep(.15)
            q.click(x,y)
        def exists(path):
            return cmd('test -f '+path+' && echo yes',check=False)=='yes'
        def digest():
            return cmd('sha256sum '+doc,check=False).split(' ')[0]
        def pid():
            return cmd('for p in $(cat /sys/fs/cgroup/system.slice/zuno-geany.service/cgroup.procs 2>/dev/null); do [ "$(readlink /proc/$p/exe)" = /usr/bin/geany ] && echo "$p" && break; done; true')
        def enter(text):
            for c in text:
                if c=='#': chord(q,'shift','3')
                elif c=='+': chord(q,'shift','equal')
                elif c=='=': q.key('equal')
                elif c=='/': q.key('slash')
                elif c=='\n': q.key('ret')
                else: type_text(c)
                time.sleep(.055)
        def file_dialog():
            time.sleep(2)
            chord(q,'ctrl','l')
            time.sleep(.8)
            chord(q,'ctrl','a')
            enter(doc)
            q.key('ret')
        def read_value():
            return cmd('runuser -u zuno -- /bin/sh '+doc)
        if stage=='greeter':
            wait('root@zunoos:/#')
            action('GEANY_QA_READY',lambda:send("stty -echo; echo GEANY_QA_''READY"))
            assert 'rauc.slot='+slot in cmd('cat /proc/cmdline').split()
            assert cmd('cat /usr/lib/zunoos/system-version')==version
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
            if first:
                assert not exists(doc) and not exists(package)
            else:
                assert data['boot_id']!=prior['boot_id'] and data['state_uuid']==prior['state_uuid']
                assert digest()==prior['saved_sha256'] and cmd('sha256sum '+package).split()[0]==pack_hash
                cmd('test ! -e /dev/disk/by-id/virtio-zuno-geany')
            return
        if phase=='stage-update':
            transition['stage_update'](cmd,data)
            data['saved_sha256']=digest()
            data['answer']=int(read_value())
            assert data['saved_sha256']==prior['saved_sha256'] and data['answer']==624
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
                action('ZUNO_NATIVE_GEANY install',lambda:click(525,510))
                until(lambda:exists(package),60)
                assert cmd('sha256sum '+package).split()[0]==pack_hash
                data['installed_allocated_bytes']=512*int(cmd('stat -c %b '+package))
                data['package_bytes']=pack.stat().st_size
                time.sleep(1)
            capture('installed-launcher')
            action('ZUNO_NATIVE_GEANY launch',lambda:click(525,510))
            until(lambda:pid().isdigit(),55)
            process=pid()
            data['elf_machine']=int(cmd(f'od -An -tu2 -j18 -N2 /proc/{process}/exe'))
            assert data['elf_machine']=={'amd64':62,'arm64':183}[arch]
            cmd(f'test "$(stat -c %u /proc/{process})" = "$(id -u zuno)" && grep -zFx GDK_BACKEND=wayland /proc/{process}/environ >/dev/null')
            def editor_ready():
                title=' '.join(w['text'].lower() for w in native['screen_words'](q) if int(w['top'])<75)
                return 'untitled' in title and 'geany' in title
            until(editor_ready,60)
            time.sleep(1)
            capture('launched')
            if first:
                chord(q,'ctrl','n')
                time.sleep(.6)
                enter(program)
                chord(q,'ctrl','s')
                file_dialog()
                expected={hashlib.sha256(s.encode()).hexdigest() for s in [program,program+'\n']}
                until(lambda:digest() in expected,30)
            else:
                chord(q,'ctrl','o')
                file_dialog()
            def visible():
                words=' '.join(w['text'].lower() for w in native['screen_words'](q))
                return 'copper' in words and 'lantern' in words
            until(visible,35)
            capture('saved-source' if first else 'reopened-source')
            data['saved_sha256']=digest()
            data['answer']=int(read_value())
            assert data['answer']==624
            if not first:
                assert data['saved_sha256']==prior['saved_sha256']
            if phase=='reopen':
                # Changing the open buffer and restoring it proves it is the original file.
                click(342,200)
                time.sleep(.3)
                chord(q,'ctrl','home')
                q.key('down')
                q.key('end')
                q.key('backspace')
                q.key('8')
                chord(q,'ctrl','s')
                until(lambda:read_value()=='625',15)
                q.key('backspace')
                q.key('7')
                chord(q,'ctrl','s')
                until(lambda:digest()==prior['saved_sha256'],15)
            time.sleep(4)
            data.update(native['idle_memory'](cmd,unit,'geany'))
            chord(q,'ctrl','q')
            until(lambda:not pid(),30)
            if phase=='updated':
                cmd('rauc status mark-active other && systemctl stop rauc.service && sync && grub-editenv /boot-state/grub/grubenv list | grep -Fx "ORDER=A B"')
                data['rollback_selected']='A'
            if phase=='reopen':
                action('ZUNO_NATIVE_GEANY remove',lambda:click(673,510))
                until(lambda:not exists(package),45)
                cmd('test ! -e /usr/bin/geany && ! mountpoint -q /run/zuno-native/geany && ! systemctl is-active --quiet '+unit)
                data['after_remove_sha256']=digest()
                assert data['after_remove_sha256']==prior['saved_sha256'] and read_value()=='624'
                capture('removed-launcher')
        except Exception:
            capture('failure')
            (evidence/'diagnostic.txt').write_text(cmd('journalctl -b -u zuno-geany.service -u zuno-geany-pack.service -u zuno-geany-package@install.service --no-pager -n 45',check=False))
            raise
    native['desktop']['run'](arch,base,disk,evidence,image_format='qcow2',authorization=exercise,
                            expected_slot=slot,qa_share=transition.get('share') if transition else None,
                            failed_trial_version=transition.get('failed_trial_version') if transition else None,
                            profile_disks=[(pack,'zuno-geany',True)] if first else (),
                            memory_mib=1536,vcpus=2,shutdown_via_console=True)
    (evidence/'receipt.json').write_text(json.dumps(data,indent=2)+'\n')
    if not transition: accepted.symlink_to(evidence.name+'/receipt.json')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('arch',choices=('amd64','arm64'))
    p.add_argument('phase',choices=('install','reopen'))
    p.add_argument('attempt',type=int)
    run(**vars(p.parse_args()))
