"""Drive the normal signed-in desktop, including distrust and a real signed update."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import runpy
import time

src=Path(__file__).resolve().parent
build=runpy.run_path(str(src/'build-desktop-update-trial.py'))
ui_test=runpy.run_path(str(src/'fresh-apps-ui.py'))['exercise']
bulk,report=build['bulk'],build['report']
package=Path('/Volumes/Seagate/ZunoOS-managed-alpha-1.3.11-qemu-r1')


def run(arch, attempt, test_id, phase):
    os.umask(0o077)
    area=bulk/arch/attempt/test_id
    logs=report/arch/attempt/test_id
    disks=area/arch
    media=area/'update-folder'
    disks.mkdir(parents=True,exist_ok=True)
    (logs/arch).mkdir(parents=True,exist_ok=True)
    if phase=='refuse':
        media.mkdir(exist_ok=True)
        trial=area.parent/'trial.qcow2'
        if trial.stat().st_mode & 0o222: raise ValueError('Incomplete trial')
        (disks/'initial.qcow2').symlink_to(trial)
        source=package/'media'/arch/'managed-alpha-update.raucb'
        index=json.loads((package/'release-index.json').read_text())
        expected=next(i['sha256'] for i in index['artifacts'] if i['path']==f'media/{arch}/{source.name}')
        with source.open('rb') as f:
            if hashlib.file_digest(f,'sha256').hexdigest()!=expected: raise ValueError('Bundle identity')
        shutil.copyfile(source,media/source.name)
        (media/source.name).chmod(0o400)
        with (media/source.name).open("rb") as f:
            if hashlib.file_digest(f,"sha256").hexdigest()!=expected: raise ValueError("Bundle copy changed")
        (media/'bad.raucb').write_bytes(b'Invalid update fixture\n')
    slot='B' if phase=='boot' else 'A'
    version='1.3.11' if phase=='boot' else '1.3.10'
    def workflow(ui):
        ui.event('SYSTEM_SNAPSHOT valid=1',lambda:ui.q.key('f12'))
        if f'version={version} slot={slot}' not in ui.guest.wait('\n').decode():
            raise ValueError('System details mismatch')
        ui.snap('system')
        if phase=='absent':
            ui.event('ZUNO_DESKTOP CONTROL_REPLY ok=0',lambda:ui.q.key('u'))
            hint=ui.snap('folder-missing').lower()
            if 'attach the qemu update folder' not in hint: raise ValueError('Missing folder instructions')
            if b'STAGE_BEGIN' in ui.guest.log.read_bytes(): raise ValueError('Unexpected staging')
            ui.event('SYSTEM_SNAPSHOT valid=1',lambda:ui.q.key('esc'))
        elif phase!='boot':
            ui.event('ZUNO_UPDATE_UI FILES count=2',lambda:ui.q.key('u'))
            ui.snap('file-list')
            if phase=='accept': ui.q.key('end')
            ui.q.key('ret')
            time.sleep(.4)
            preview=ui.snap('review')
            if 'install signed update' not in preview.lower(): raise ValueError('Missing confirmation')
            if phase=='refuse':
                ui.event('ZUNO_UPDATE_UI FILES count=2',lambda:ui.q.key('esc'))
                if b'STAGE_BEGIN' in ui.guest.log.read_bytes(): raise ValueError('Cancel staged a file')
                ui.q.key('ret')
            ui.event('ZUNO_UPDATE_UI SUBMITTED',lambda:ui.q.key('ret'))
            ui.guest.wait('TRUST_REFUSED inactive_slot_untouched=1' if phase=='refuse' else
                          'INSTALL_WORKER_COMPLETE verified_exit=0',timeout=700)
            deadline=time.monotonic()+180
            while time.monotonic()<deadline:
                ui.event('ZUNO_DESKTOP CONTROL_REPLY',lambda:ui.q.key('r'))
                text=ui.guest.log.read_bytes()
                if (b'ZUNO_UPDATE_UI REFUSED' if phase=='refuse' else b'ZUNO_UPDATE_UI READY') in text: break
                time.sleep(1)
            else: raise ValueError('Desktop did not report terminal result')
            ui.snap('result')
            ui.event('SYSTEM_SNAPSHOT valid=1',lambda:ui.q.key('esc'))
        ui.q.key('esc')
        time.sleep(.6)
    parent={'refuse':'initial','accept':'refuse','boot':'accept','absent':'initial'}[phase]
    ui_test(arch,'desktop',phase,parent,'reboot',location=(area,logs),workflow=workflow,
            expected_slot=slot,expected_version=version,update_folder=media if phase in ('refuse','accept') else None)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('arch',choices=['amd64','arm64'])
    p.add_argument('attempt')
    p.add_argument('test_id')
    p.add_argument('phase',choices=['refuse','accept','boot','absent'])
    run(**vars(p.parse_args()))
