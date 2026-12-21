"""Install the owner-signed update from the prior picker desktop and exercise both slots."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import runpy
import time

scripts = Path(__file__).resolve().parent
cfg = runpy.run_path(str(scripts/'build-desktop-picker-1312.py'))
exercise = runpy.run_path(str(scripts/'fresh-apps-ui.py'))['exercise']
control = runpy.run_path(str(scripts/'test-fresh-retention-ab.py'))['control']
release = cfg['report']


def run(arch, phase, *, location=None, parent_name=None, label=None, failed_trial=None, signed_bundle=None):
    os.umask(0o077)
    bulk, report = location or (cfg['bulk']/'signed-tests', release/'signed-tests')
    disks, logs = bulk/arch, report/arch
    area = disks/'picker-folder'
    if phase in ('install', 'retry', 'rollback'):
        proof = json.loads((release/'signed-bundle-verification.json').read_bytes())['architectures'][arch]
    signed = signed_bundle or release/arch/'media/managed-alpha.raucb'
    if phase == 'install':
        disks.mkdir(parents=True)
        logs.mkdir(parents=True)
        with signed.open('rb') as f:
            if hashlib.file_digest(f, 'sha256').hexdigest() != proof['bundle_sha256']:
                raise ValueError('Incorrect signed bundle')
        baseline = cfg['trial']['bulk']/arch/'r2/trial.qcow2'
        (disks/'original.qcow2').symlink_to(baseline)
        area.mkdir()
        os.link(signed.resolve(), area/signed.name)
        (area/'bad.raucb').write_bytes(b'Invalid ZunoOS picker test bundle\n')
    if phase == 'rollback':
        keys = json.loads((scripts.parent/'config/c2-credentials.local.json').read_bytes())[arch]
        control(arch, disks/'updated.qcow2', disks/'rollback.qcow2', logs/'rollback', 'B', proof, keys,
                package_media=Path('/Volumes/Seagate/ZunoOS-managed-alpha-1.3.11-qemu-r1/media')/arch,
                running_version='1.3.12')
        return

    slot, version = ('B', '1.3.12') if phase == 'updated' else ('A', '1.3.10')
    install_signed = phase in ("install", "retry")
    def workflow(ui):
        def review(filename):
            ui.q.key('ret')
            time.sleep(.5)
            text = ui.snap('review-'+filename).lower()
            if filename not in text or 'install signed update' not in text:
                raise ValueError('Incorrect bundle review: '+filename)
        ui.event('SYSTEM_SNAPSHOT valid=1', lambda: ui.q.key('f12'))
        if f'version={version} slot={slot}' not in ui.guest.wait('\n').decode():
            raise ValueError('Incorrect active root')
        if version not in ui.snap('system'):
            raise ValueError('Incorrect displayed version')
        ui.event('ZUNO_UPDATE_UI FILES count=2', lambda: ui.q.key('u'))
        ui.snap('picker')
        ui.q.key('end')
        review(signed.name)
        if not install_signed:
            ui.event('ZUNO_UPDATE_UI FILES count=2', lambda: ui.q.key('esc'))
            if b'INSTALL_WORKER_BEGIN' in ui.guest.log.read_bytes():
                raise ValueError('Cancel started an installation')
            ui.q.key('home')
            review('bad.raucb')
        ui.event('ZUNO_UPDATE_UI SUBMITTED', lambda: ui.q.key('ret'))
        if install_signed:
            ui.guest.wait('ZUNO_TRUST VERIFIED manifest_sha256='+proof['manifest_sha256']+' payload_verity=1',timeout=600)
            ui.guest.wait('INSTALL_WORKER_COMPLETE verified_exit=0',timeout=600)
            mark = b'ZUNO_UPDATE_UI READY'
        else:
            ui.guest.wait('TRUST_REFUSED inactive_slot_untouched=1',timeout=180)
            mark = b'ZUNO_UPDATE_UI REFUSED'
        end = time.monotonic()+150
        while time.monotonic() < end:
            ui.event('ZUNO_DESKTOP CONTROL_REPLY',lambda: ui.q.key('r'))
            if mark in ui.guest.log.read_bytes():
                break
            time.sleep(.8)
        else:
            raise ValueError('No terminal update result')
        text = ui.snap('result').lower()
        if not install_signed and 'update refused or failed' not in text:
            raise ValueError('Missing visible refusal')
        ui.event('SYSTEM_SNAPSHOT valid=1', lambda: ui.q.key('esc'))
        ui.q.key('esc')
        time.sleep(.5)
    parent={'install':'original','updated':'install','restored':'rollback','retry':'cold-boot'}[phase]
    exercise(arch,'desktop',label or phase,parent_name or parent,'reboot',location=(bulk,report),workflow=workflow,
             expected_slot=slot,expected_version=version,update_folder=area,failed_trial=failed_trial)


if __name__ == '__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('arch',choices=('amd64','arm64'))
    p.add_argument('phase',choices=('install','updated','rollback','restored'))
    run(**vars(p.parse_args()))
