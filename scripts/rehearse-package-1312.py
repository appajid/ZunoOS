"""Use packaged media to update a stock 1.3.10 installation and log in to 1.3.12."""
import argparse
import json
from pathlib import Path
import runpy
import time

scripts=Path(__file__).resolve().parent
pkg=runpy.run_path(str(scripts/'package-managed-alpha-1312.py'))
old=runpy.run_path(str(scripts/'rehearse-1311-desktop.py'))
qa=old['qa']
default_bulk=Path('/Volumes/Seagate/ZunoOS-managed-alpha-1312-package-tests-r1')
default_report=pkg['evidence']/'stock-update'


def run(arch,phase, *, location=None, source=None):
    bulk,report=location or (default_bulk,default_report)
    disks,logs=bulk/arch,report/arch
    media=pkg['package']/'media'/arch
    if phase=='stage':
        disks.mkdir(parents=True,exist_ok=True)
        logs.mkdir(parents=True,exist_ok=True)
        proof=pkg['read'](pkg['evidence']/(arch+'-media.json'))['update']
        manifest=pkg['updates']/arch/'update-manifest.raucm'
        pkg['require'](pkg['sha'](manifest)==proof['manifest_sha256'],manifest)
        keys=json.loads((scripts.parent/'config/c2-credentials.local.json').read_bytes())[arch]
        qa['control'](arch,source or old['bulk']/arch/'desktop-A.qcow2',disks/'stage.qcow2',logs/'stage','A',proof,keys,
                      package_media=media,manifest_path=manifest,stage_timeout=600)
        return
    def workflow(ui):
        ui.event('SYSTEM_SNAPSHOT valid=1',lambda:ui.q.key('f12'))
        if 'version=1.3.12 slot=B' not in ui.guest.wait('\n').decode() or '1.3.12' not in ui.snap('system'):
            raise ValueError('Incorrect active slot or version')
        ui.event('ZUNO_UPDATE_UI FILES count=1',lambda:ui.q.key('u'))
        ui.q.key('ret')
        time.sleep(.5)
        if 'managed-alpha-update.raucb' not in ui.snap('review').lower(): raise ValueError('Incorrect bundle selection')
        ui.event('ZUNO_UPDATE_UI FILES count=1',lambda:ui.q.key('esc'))
        if b'INSTALL_WORKER_BEGIN' in ui.guest.log.read_bytes(): raise ValueError('Cancellation started an update')
        ui.event('SYSTEM_SNAPSHOT valid=1',lambda:ui.q.key('esc'))
        ui.q.key('esc')
        time.sleep(.5)
    qa['qa']['desktop']['exercise'](arch,'desktop','boot','stage','reboot',location=(bulk,report),
                                   workflow=workflow,expected_slot='B',expected_version='1.3.12',update_folder=media)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('arch',choices=('amd64','arm64'))
    parser.add_argument('phase',choices=('stage','boot'))
    run(**vars(parser.parse_args()))
