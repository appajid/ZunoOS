"""Exercise the released installer on blank disks, then stage, boot and inspect 1.3.12."""
import argparse
import json
import os
from pathlib import Path
import runpy
import time

scripts=Path(__file__).resolve().parent
install=runpy.run_path(str(scripts/'rehearse-1311-clean-install.py'))['install']
previous=runpy.run_path(str(scripts/'rehearse-package-1312.py'))
package=previous['pkg']['package']
bulk=Path('/Volumes/Seagate/ZunoOS-1312-clean-install-r1')
report=previous['pkg']['build']/'1312-clean-install-r1'


def run(arch, phase):
    os.umask(0o077)
    host=json.loads((report/'host-verification.json').read_bytes())
    if host!={'candidate':'managed-alpha-1-3-12-qemu-r1','verified_artifacts':9}:
        raise RuntimeError('Signed package check missing')
    if phase=='install':
        bulk.mkdir(exist_ok=True)
        install(arch,bulk=bulk,report=report,package=package)
        return
    disks=bulk/arch
    if phase=='audit':
        hash_root=runpy.run_path(str(scripts/'audit-desktop-update-trial.py'))['hash_root']
        checks={}
        for label in ('stage','desktop-B'):
            disk=disks/(label+'.qcow2')
            if disk.stat().st_mode & 0o222: raise RuntimeError('Expected a frozen disk')
            check=hash_root(disk,disks,0,'A')
            checks[label]={k:check[k] for k in ('offset','bytes','partition_sha256')}
        if checks['stage']!=checks['desktop-B']: raise RuntimeError('Picker check changed slot A')
        (report/arch/'inactive-slot.json').write_text(json.dumps(checks,indent=2)+'\n')
        return
    if phase=='stage':
        previous['run'](arch,'stage',location=(bulk,report),source=disks/'desktop-A.qcow2')
        return
    slot=phase
    version='1.3.10' if slot=='A' else '1.3.12'
    folder=disks/'picker'
    bundle='managed-alpha-update.raucb'
    bad='test-invalid.raucb'
    if slot=='B':
        folder.mkdir(exist_ok=True)
        if not (folder/bundle).exists():
            os.link(package/'media'/arch/bundle,folder/bundle)
        (folder/bad).write_bytes(b'ZunoOS malformed picker test fixture\n')
    def workflow(ui):
        ui.snap('desktop')
        ui.event('SYSTEM_SNAPSHOT valid=1',lambda:ui.q.key('f12'))
        if f'version={version} slot={slot}' not in ui.guest.wait('\n').decode() or version not in ui.snap('system'):
            raise ValueError('Wrong clean-install desktop')
        if slot=='B':
            ui.event('ZUNO_UPDATE_UI FILES count=2',lambda:ui.q.key('u'))
            ui.snap('picker')
            ui.q.key('home')
            ui.q.key('ret')
            time.sleep(.5)
            if bundle not in ui.snap('review').lower(): raise ValueError('Unexpected signed selection')
            ui.event('ZUNO_UPDATE_UI FILES count=2',lambda:ui.q.key('esc'))
            if b'INSTALL_WORKER_BEGIN' in ui.guest.log.read_bytes(): raise ValueError('Cancel staged a file')
            ui.q.key('end')
            ui.q.key('ret')
            time.sleep(.5)
            if bad not in ui.snap('bad-review').lower(): raise ValueError('Unexpected malformed selection')
            ui.event('ZUNO_UPDATE_UI SUBMITTED',lambda:ui.q.key('ret'))
            ui.guest.wait('TRUST_REFUSED inactive_slot_untouched=1',timeout=120)
            end=time.monotonic()+120
            while time.monotonic()<end:
                ui.event('ZUNO_DESKTOP CONTROL_REPLY',lambda:ui.q.key('r'))
                if b'ZUNO_UPDATE_UI REFUSED' in ui.guest.log.read_bytes(): break
                time.sleep(1)
            else: raise RuntimeError('Picker did not report refusal')
            if 'update refused or failed' not in ui.snap('refusal').lower(): raise RuntimeError('Missing visible refusal')
            ui.event('SYSTEM_SNAPSHOT valid=1',lambda:ui.q.key('esc'))
        ui.q.key('esc')
        time.sleep(.5)
    previous['qa']['qa']['desktop']['exercise'](arch,'desktop','desktop-'+slot,'installed' if slot=='A' else 'stage','reboot',
        location=(bulk,report),workflow=workflow,expected_slot=slot,expected_version=version,update_folder=folder if slot=='B' else None)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('arch',choices=('amd64','arm64'))
    p.add_argument('phase',choices=('install','A','stage','B','audit'))
    run(**vars(p.parse_args()))
