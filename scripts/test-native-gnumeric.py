"""Qualify native office applications across two separate desktop boots."""
import argparse
import base64
import gzip
import hashlib
import json
import runpy
import subprocess
import tempfile
import time
import xml.etree.ElementTree as ET
from pathlib import Path
from test_desktop import chord

repo=Path(__file__).resolve().parents[1]
native=runpy.run_path(str(repo/'scripts/test-native-editor.py'))
build=native['BUILD']
out=build/'native-gnumeric-r1'
until=native['check_until']
sha=native['sha']
unit='zuno-gnumeric.service'
package='/state/zuno-native/gnumeric.squashfs'


def workbook(cmd,doc):
    raw=base64.b64decode(cmd('base64 -w0 '+doc),validate=True)
    xml=ET.fromstring(gzip.decompress(raw) if raw.startswith(b'\x1f\x8b') else raw)
    cells={(int(c.attrib['Row']),int(c.attrib['Col'])):c.text for c in xml.findall('.//{*}Cells/{*}Cell')}
    assert cells=={(0,0):'Budget',(1,0):'3200',(2,0):'1121',(3,0):'=A2+A3'},cells
    return hashlib.sha256(raw).hexdigest(),len(raw)


def rich_document(cmd,doc):
    raw=base64.b64decode(cmd('base64 -w0 '+doc),validate=True)
    tree=ET.fromstring(raw)
    paragraphs=tree.findall('./{*}section/{*}p')
    assert [''.join(p.itertext()).strip() for p in paragraphs]==['Travel log','Cedar forest']
    def bold_text(paragraph):
        return ''.join(''.join(span.itertext()) for span in paragraph.findall('.//{*}c')
                       if 'font-weight:bold' in span.get('props','').replace(' ',''))
    assert bold_text(paragraphs[0])=='Travel log' and not bold_text(paragraphs[1])
    return hashlib.sha256(raw).hexdigest(),len(raw)


def enter_workbook(q,type_text):
    for value in ('Budget','3200','1121'):
        type_text(value)
        q.key('ret')
    q.key('equal')
    type_text('a2')
    chord(q,'shift','equal')
    type_text('a3')
    q.key('ret')


def enter_document(q,type_text):
    chord(q,'ctrl','b')
    type_text('Travel log')
    chord(q,'ctrl','b')
    q.key('ret')
    type_text('Cedar forest')


def run(arch,series,phase,attempt,*,transition=None,app='gnumeric'):
    folder=build/f'native-{app}-r1'/arch
    sheet=app=='gnumeric'
    unit=f'zuno-{app}.service'
    package=f'/state/zuno-native/{app}.squashfs'
    inspect_file=workbook if sheet else rich_document
    digest_key='workbook_sha256' if sheet else 'document_sha256'
    content_tokens=('budget','4321') if sheet else ('travel','cedar','forest')
    label='workbook' if sheet else 'document'
    launch_x,remove_x=(120,300) if sheet else (530,690)
    first=phase=='install'
    evidence=folder/f'{series}-{phase}-{attempt}'
    accepted=folder/f'{series}-{phase}.json'
    slot='A'
    version='1.3.4' if sheet else '1.3.5'
    if transition:
        evidence=transition['evidence']
        slot=transition['slot']
        version=transition['version']
    elif accepted.exists():
        raise FileExistsError(accepted)
    overlay=evidence.with_suffix('.qcow2')
    root=transition['root'] if transition else folder/'root.squashfs'
    pack=folder/f'{app}.squashfs'
    root_hash=sha(root)
    pack_hash=sha(pack)
    if slot=='A': assert root_hash==(folder/'root.sha256').read_text().split()[0]
    assert pack_hash==(folder/f'{app}.sha256').read_text().split()[0]
    doc='/state/zuno-user/'+(f'budget-{arch}.gnumeric' if sheet else f'trip-{arch}.abw')
    record=dict(architecture=arch,phase=phase,document=doc,root_sha256=root_hash,package_sha256=pack_hash)
    if first:
        if sheet:
            parent=build/'native-net-r1'/arch/'r2-reopen.qcow2'
        else:
            previous=(build/'native-gnumeric-r1'/arch/'r1-reopen.json').resolve(strict=True)
            parent=previous.parent.with_suffix('.qcow2')
        base=folder/f'{series}-slot-{attempt}.qcow2'
        if base.exists():raise FileExistsError(base)
        subprocess.run(['qemu-img','create','-q','-f','qcow2','-F','qcow2','-b',parent,base],check=True)
        base.chmod(0o600)
        with tempfile.TemporaryDirectory() as tmp:
            runpy.run_path(str(repo/'scripts/run-rc2-version.py'))['write_root_slot'](
                build/'notepad-ab-persistence-r1'/arch/'baseline.raw',root,base,Path(tmp),'A')
    else:
        install=(folder/f'{series}-install.json').resolve(strict=True)
        prior=json.loads(install.read_bytes())
        base=install.parent.with_suffix('.qcow2')
        if transition:
            base=transition['base']
            record.update(slot=slot,version=version,disk=overlay.name)
    def exercise(stage,q,log,action,wait,login,capture,send,type_text):
        cmd=native['QA']['serial_command'](log,send,q.process)
        def click(x,y):
            q.execute('input-send-event',{'events':[{'type':'abs','data':{'axis':a,'value':0}} for a in ('x','y')]})
            time.sleep(.15)
            q.click(x,y)
        def pid():
            return cmd(f'for p in $(cat /sys/fs/cgroup/system.slice/{unit}/cgroup.procs 2>/dev/null); do if [ "$(cat /proc/$p/comm 2>/dev/null)" = {app} ]; then echo $p; break; fi; done')
        def exists(path):
            return cmd('test -f '+path+' && echo yes',check=False)=='yes'
        def frame_text():
            return ' '.join(r['text'].lower() for r in native['screen_words'](q))
        def abiword_ready():
            # The launcher also displays the app name. Wait for the editor's own toolbar.
            with tempfile.TemporaryDirectory() as tmp:
                frame=Path(tmp)/'desktop.ppm'
                q.execute('screendump',{'filename':str(frame)})
                raster=subprocess.check_output(['magick',str(frame),'-colorspace','gray','-resize','200%','-threshold','75%','png:-'])
                text=subprocess.run(['tesseract','stdin','stdout','--psm','11'],input=raster,
                                    stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,check=True).stdout.lower()
                return b'page width' in text and b'times new roman' in text
        def choose_file():
            chord(q,'ctrl','l')
            time.sleep(.8)
            chord(q,'ctrl','a')
            for ch in doc:
                if ch=='/':q.key('slash')
                else:type_text(ch)
                time.sleep(.05)
            q.key('ret')
        if stage=='greeter':
            wait('root@zunoos:/#')
            action('SHEET_QA_READY',lambda:send("stty -echo; echo SHEET_QA_''READY"))
            part=4 if slot=='A' else 5
            cmd(f'grep -qw rauc.slot={slot} /proc/cmdline')
            assert cmd(f'head -c {root.stat().st_size} /dev/vda{part} | sha256sum',timeout=450).split()[0]==root_hash
            assert cmd('findmnt -nro SOURCE -T /state/zuno-user')=='/dev/mapper/zuno-state'
            assert cmd('cat /usr/lib/zunoos/system-version')==version
            if phase=='automatic':
                target=transition['trial_root']
                actual=cmd(f'head -c {target.stat().st_size} /dev/vda5 | sha256sum',timeout=450).split()[0]
                assert actual==transition['trial_root_sha256']
                record['retained_b_sha256']=actual
                assert 'systemd.mask=zuno-session.service' not in cmd('cat /proc/cmdline')
                record['grubenv']=cmd('grub-editenv /boot-state/grub/grubenv list')
                assert {'B_TRY=1','A_OK=1','A_TRY=0'}<=set(record['grubenv'].splitlines())
            record['boot_id']=cmd('cat /proc/sys/kernel/random/boot_id')
            record['state_uuid']=cmd('blkid -s UUID -o value /dev/mapper/zuno-state')
            cmd(f'test ! -e /usr/bin/{app} && test ! -e /state/zuno-native/mousepad.squashfs && test ! -e /state/zuno-native/net.squashfs')
            if not sheet: cmd('test ! -e /state/zuno-native/gnumeric.squashfs')
            if first:
                cmd(f'test ! -e {package} && test ! -e {doc}')
            else:
                assert record['boot_id']!=prior['boot_id'] and record['state_uuid']==prior['state_uuid']
                cmd(f'test ! -e /dev/disk/by-id/virtio-zuno-{app}')
                assert cmd('sha256sum '+doc).split()[0]==prior[digest_key]
                assert cmd('sha256sum '+package).split()[0]==pack_hash
            return
        if phase=='stage-update':
            transition['stage_update'](cmd,record)
            record[digest_key],record['document_bytes']=inspect_file(cmd,doc)
            assert record[digest_key]==prior[digest_key]
            return
        try:
            action('ZUNO_DESKTOP PAGE id=4',lambda:click(613,719))
            record['before_state_used_bytes']=int(cmd('df -B1 --output=used /state | tail -1'))
            if first:
                action(f'ZUNO_NATIVE_{app.upper()} install',lambda:click(launch_x,464))
                until(lambda:exists(package),60)
                assert cmd('sha256sum '+package).split()[0]==pack_hash
                record['installed_allocated_bytes']=512*int(cmd('stat -c %b '+package))
                time.sleep(1)
            action(f'ZUNO_NATIVE_{app.upper()} launch',lambda:click(launch_x,464))
            until(lambda:pid().isdigit(),60)
            proc=pid()
            assert cmd(f'readlink /proc/{proc}/exe')==f'/usr/bin/{app}'
            record['elf_machine']=int(cmd(f'od -An -tu2 -j18 -N2 /proc/{proc}/exe'))
            assert record['elf_machine']=={'amd64':62,'arm64':183}[arch]
            cmd(f'test "$(stat -c %u /proc/{proc})" = "$(id -u zuno)" && grep -zFx GDK_BACKEND=wayland /proc/{proc}/environ >/dev/null')
            if sheet:
                until(lambda:app in frame_text() or 'sheet1' in frame_text(),70)
            else:
                until(abiword_ready,90)
            time.sleep(1.5)
            if first:
                if sheet: enter_workbook(q,type_text)
                else: enter_document(q,type_text)
                time.sleep(1)
                chord(q,'ctrl','s')
                time.sleep(2)
                choose_file()
                until(lambda:exists(doc),35)
            else:
                chord(q,'ctrl','o')
                time.sleep(2)
                choose_file()
            shot=('saved-' if first else 'reopened-')+label
            def content_visible():
                capture(shot)
                text=subprocess.check_output(['tesseract',str(evidence/(shot+'.png')),'stdout','--psm','11'],
                                             stderr=subprocess.DEVNULL,text=True).lower()
                if not all(word in text for word in content_tokens):
                    return False
                record['screen_text']=' '.join(text.split())
                return True
            until(content_visible,60)
            record[digest_key],record['document_bytes']=inspect_file(cmd,doc)
            if not first:
                assert record[digest_key]==prior[digest_key]
            time.sleep(4)
            record.update(native['idle_memory'](cmd,unit,app))
            chord(q,'ctrl','q')
            until(lambda:pid()=='',30)
            if phase=='updated':
                cmd('rauc status mark-active other && systemctl stop rauc.service && sync && grub-editenv /boot-state/grub/grubenv list | grep -Fx "ORDER=A B"')
                record['rollback_selected']='A'
            if phase=='reopen':
                action(f'ZUNO_NATIVE_{app.upper()} remove',lambda:click(remove_x,464))
                until(lambda:not exists(package),30)
                cmd(f'test ! -e /usr/bin/{app} && ! mountpoint -q /run/zuno-native/{app} && ! systemctl is-active --quiet '+unit)
                record['after_remove_sha256'],_=inspect_file(cmd,doc)
                assert record['after_remove_sha256']==record[digest_key]==prior[digest_key]
                capture('removed-launcher')
            record['after_state_used_bytes']=int(cmd('df -B1 --output=used /state | tail -1'))
        except Exception:
            capture('failure')
            (evidence/'diagnostic.txt').write_text(cmd(f'journalctl -b -u {unit} -u zuno-{app}-pack.service -u zuno-{app}-package@install.service -n 50 --no-pager',check=False)+'\n')
            raise
    native['desktop']['run'](arch,base,overlay,evidence,authorization=exercise,image_format='qcow2',
            failed_trial_version=transition.get('failed_trial_version') if transition else None,
            expected_slot=slot,qa_share=transition.get('share') if transition else None,
            profile_disks=[(pack,f'zuno-{app}',True)] if first else (),
            memory_mib=1536,vcpus=2,shutdown_via_console=True)
    (evidence/'receipt.json').write_text(json.dumps(record,indent=2)+'\n')
    if not transition: accepted.symlink_to(evidence.name+'/receipt.json')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('arch',choices=('amd64','arm64'))
    parser.add_argument('series')
    parser.add_argument('phase',choices=('install','reopen'))
    parser.add_argument('attempt',type=int)
    parser.add_argument('--app',choices=('gnumeric','abiword'),default='gnumeric')
    run(**vars(parser.parse_args()))
