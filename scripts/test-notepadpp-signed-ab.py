"""Exercise a GUI-saved Windows file through the existing signed 1.3.2 update."""
import argparse
import base64
import hashlib
import json
from pathlib import Path
import re
import runpy
import secrets
import struct
import subprocess
import tempfile
import time

from test_desktop import chord

REPO = Path(__file__).resolve().parents[1]
QA = runpy.run_path(str(REPO/'scripts/test-third-party-apk.py'))
desktop = QA['DESKTOP']
images = (REPO/'build/desktop-app-integration-r1/r11').resolve()
original = (REPO/'build/notepad-ab-persistence-r1').resolve()
signed = original/'revision-2'
destination = (REPO/'build/notepadpp-ab-persistence-r1').resolve()
parents = {'save': None, 'install': 'save', 'updated': 'install', 'rollback': 'updated'}
document = '/state/zuno-notepad/work/saved-note.txt'
exe = '/state/zuno-notepad/prefix/drive_c/notepad/notepad++.exe'
sha = desktop['sha']


def ocr(q, folder, label, expected, seconds=80):
    """Inspect the QEMU scanout, independently of guest file or session contents."""
    deadline = time.monotonic()+seconds
    with tempfile.TemporaryDirectory(prefix='zuno-npp-screen-') as scratch:
        frame = Path(scratch)/'screen.ppm'
        while True:
            q.execute('screendump', {'filename': str(frame)})
            png = subprocess.check_output(['magick',frame,'-resize','250%','-colorspace','gray','png:-'])
            text = subprocess.run(['tesseract','stdin','stdout','--psm','6'],input=png,
                                  capture_output=True,check=True).stdout.decode(errors='replace')
            # Window placement varies with the desktop panel and title-bar height.
            # Segment the editor body so the menu and dock do not confuse OCR.
            if expected not in ' '.join(text.lower().split()):
                body = subprocess.check_output(['magick',frame,'-crop','770x75+64+105','+repage',
                                                '-resize','300%','-colorspace','gray','png:-'])
                text += '\n' + subprocess.run(['tesseract','stdin','stdout','--psm','6'],input=body,
                                              capture_output=True,check=True).stdout.decode(errors='replace')
            for top in (104, 128):
                if expected in ' '.join(text.lower().split()):
                    break
                line = subprocess.check_output(['magick',frame,'-crop',f'920x16+64+{top}','+repage',
                                                '-resize','300%','-colorspace','gray','png:-'])
                text += '\n' + subprocess.run(['tesseract','stdin','stdout','--psm','7'],input=line,
                                              capture_output=True,check=True).stdout.decode(errors='replace')
            if expected in ' '.join(text.lower().split()) or time.monotonic()>=deadline:
                (folder/(label+'.ocr.txt')).write_text(text)
                subprocess.run(['magick',frame,folder/(label+'.png')],check=True)
                if expected not in ' '.join(text.lower().split()):
                    raise RuntimeError(f'{label}: expected editor text missing from screenshot')
                return
            time.sleep(2)


def run(arch,phase,attempt):
    work = destination/arch
    work.mkdir(parents=True,exist_ok=True)
    out = work/f'{phase}-{attempt}'
    disk = work/(out.name+'.qcow2')
    if any(p.exists() for p in (out,disk,work/(phase+'-receipt.json'))):
        raise FileExistsError(out)
    parent = (original/arch/'baseline.raw' if phase=='save' else
              (work/(parents[phase]+'-accepted.qcow2')).resolve(strict=True))
    baseline = None if phase=='save' else json.loads((work/'save-receipt.json').read_bytes())
    words = ('meadow', 'river', 'summer', 'cedar', 'harbor', 'garden', 'forest', 'maple', 'silver', 'winter')
    marker = ('copper' if arch=='amd64' else 'amber')+' '+' '.join(secrets.SystemRandom().sample(words,4)) if baseline is None else baseline['marker']
    slot = 'B' if phase=='updated' else 'A'
    version = '1.3.2' if slot=='B' else '1.3.1'
    root = (signed if slot=='B' else images)/arch/'root.squashfs'
    root_hash = sha(root)
    pack = images/arch/'windows.squashfs'
    pin = next(line.split()[0] for line in (images/arch/'candidate.sha256').read_text().splitlines() if line.endswith('  windows.squashfs'))
    if sha(pack)!=pin:
        raise RuntimeError('Windows pack digest mismatch')
    receipt = dict(architecture=arch,phase=phase,slot=slot,os_version=version,marker=marker,windows_pack_sha256=pin)

    def exercise(when,q,log,action,wait,login,capture,send,type_text):
        cmd=QA['serial_command'](log,send)
        if when=='greeter':
            wait('root@zunoos:/#')
            action('NPP_SERIAL_READY',lambda:send("stty -echo; printf '\\nNPP_SERIAL_''READY\\n'"))
            cmd(f'grep -qw rauc.slot={slot} /proc/cmdline && test "$(cat /usr/lib/zunoos/system-version)" = {version}')
            part=5 if slot=='B' else 4
            actual=cmd(f'head -c {root.stat().st_size} /dev/vda{part} | sha256sum',timeout=420).split()[0]
            if actual!=root_hash: raise RuntimeError('Booted partition digest mismatch')
            device=cmd('findmnt -nro SOURCE -T /state/zuno-notepad')
            if device!='/dev/mapper/zuno-state': raise RuntimeError('Unexpected storage '+device)
            receipt.update(root_sha256=actual,state_uuid=cmd('blkid -s UUID -o value '+device),
                           installation=cmd('cat /state/installation-complete'))
            if baseline and any(baseline[k]!=receipt[k] for k in ('state_uuid','installation')):
                raise RuntimeError('Persistent installation identity changed')
            if phase=='save':
                cmd(f'test ! -e {document} && test ! -e /state/zuno-notepad/prefix')
            return

        def file_check():
            data=base64.b64decode(cmd(f'base64 -w0 {document}'),validate=True)
            digest=hashlib.sha256(data).hexdigest()
            if not baseline:
                if data not in [(marker+end).encode() for end in ('\n','\r\n')]:
                    raise RuntimeError(f'Unexpected saved bytes {data!r}')
            elif digest!=baseline['file_sha256']:
                raise RuntimeError('Saved document digest changed')
            receipt.update(file_sha256=digest,bytes=len(data))
            (out/'document-readback.txt').write_bytes(data)

        if phase=='install':
            file_check()
            pkg=signed/arch/'media/managed-alpha.raucb'
            proof=json.loads((signed/'signed-bundle-verification.json').read_bytes())['architectures'][arch]
            if sha(pkg)!=proof['bundle_sha256']: raise RuntimeError('Signed update bundle changed')
            cmd('mount -t 9p -o ro,trans=virtio,version=9p2000.L rc2-qa /state/inbox')
            result=cmd('/usr/lib/zunoos/zuno-update stage managed-alpha.raucb; rc=$?; while [ "$rc" = 75 ]; do sleep 2; /usr/lib/zunoos/zuno-update stage-status; rc=$?; done; exit "$rc"',timeout=1500)
            journal=cmd('journalctl -b --no-pager | grep -E "ZUNO_TRUST VERIFIED|INSTALL_WORKER_COMPLETE" | tail -6')
            (out/'update.log').write_text(result+'\n'+journal+'\n')
            if ('ZUNO_TRUST VERIFIED manifest_sha256='+proof['manifest_sha256']+' payload_verity=1' not in journal
                    or 'INSTALL_WORKER_COMPLETE verified_exit=0' not in journal):
                raise RuntimeError('Missing signed installation evidence')
            target=signed/arch/'root.squashfs'
            installed=cmd(f'head -c {target.stat().st_size} /dev/vda5 | sha256sum',timeout=420).split()[0]
            if installed!=sha(target): raise RuntimeError('Slot B readback failed')
            receipt.update(installed_sha256=installed,**proof)
            return

        def choose(index):
            q.key('home')
            for _ in range(index): q.key('right')
            q.key('ret')

        def path_in_dialog():
            chord(q,'ctrl','a')
            type_text('D')
            chord(q,'shift','semicolon')
            q.key('backslash')
            type_text('saved-note.txt')
            q.key('ret')

        def open_editor():
            choose(offset+1)
            wait('M11_GUI_LAUNCH action=launch',count=launch_count,timeout=150)
            ocr(q,out,'launch-'+str(launch_count),'windows editor test',100)

        offset=4 if arch=='amd64' else 0
        action('ZUNO_DESKTOP PAGE id=4',lambda:choose(4))
        if phase=='save':
            choose(offset)
            wait('M11_PREPARED',timeout=330)
        else:
            file_check()
        cmd('test "$(cat /state/zuno-notepad/prefix/.zuno-ready)" = "notepad++ 8.9.9.1"')
        header=base64.b64decode(cmd(f'head -c 1024 {exe} | base64 -w0'))
        pe=int.from_bytes(header[60:64],'little')
        if header[:2]!=b'MZ' or header[pe:pe+4]!=b'PE\0\0' or struct.unpack_from('<H',header,pe+4)[0]!=({'amd64':0x8664,'arm64':0xaa64}[arch]):
            raise RuntimeError('Unexpected Windows PE architecture')
        receipt['editor_sha256']=cmd(f'sha256sum {exe}').split()[0]
        if baseline and receipt['editor_sha256']!=baseline['editor_sha256']: raise RuntimeError('Editor executable changed')
        launch_count=1
        open_editor()
        if phase=='save':
            chord(q,'ctrl','a')
            type_text(marker)
            q.key('ret')
            chord(q,'ctrl','alt','s')
            time.sleep(2)
            path_in_dialog()
            cmd(f'for i in $(seq 1 30); do test -s {document} && exit 0; sleep 1; done; exit 1',timeout=45)
            file_check()
            chord(q,'alt','f4')
            wait('M11_GUI_EXIT action=launch',timeout=120)
            launch_count+=1
            open_editor()
        chord(q,'ctrl','o')
        time.sleep(2)
        path_in_dialog()
        time.sleep(2)
        chord(q,'ctrl','end')
        ocr(q,out,'reopened-document',marker,100)
        # Distinguish the GUI editor from its launcher and a cached session.
        cmd("grep -il 'notepad[+][+]\\.exe' /proc/[0-9]*/maps 2>/dev/null | grep -q .")
        chord(q,'alt','f4')
        wait('M11_GUI_EXIT action=launch',count=launch_count,timeout=120)
        file_check()
        if phase=='updated':
            cmd('rauc status mark-active other && systemctl stop rauc.service && sync && grub-editenv /boot-state/grub/grubenv list | grep -Fx "ORDER=A B"')
            receipt['rollback_selected']='A'
        cmd('sync')

    desktop['run'](arch,parent,disk,out,expected_slot=slot,image_format='raw' if phase=='save' else 'qcow2',
        authorization=exercise,qa_share=signed/arch/'media' if phase=='install' else None,
        profile_disks=[(pack,'zuno-winprofile',True)],memory_mib=1024,vcpus=2,shutdown_via_console=True)
    (out/'receipt.json').write_text(json.dumps(receipt,indent=2)+'\n')
    (work/(phase+'-receipt.json')).symlink_to(out.name+'/receipt.json')
    (work/(phase+'-accepted.qcow2')).symlink_to(disk.name)
    print('NOTEPADPP_VERIFIED',arch,phase,flush=True)

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('arch',choices=('amd64','arm64'))
    parser.add_argument('phase',choices=parents)
    parser.add_argument('attempt',type=int)
    args=parser.parse_args()
    run(args.arch,args.phase,args.attempt)
