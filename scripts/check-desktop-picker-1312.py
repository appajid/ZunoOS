"""Exercise the 1.3.12 desktop with a construction bundle and a signed control."""
import argparse
from pathlib import Path
import runpy
import time

scripts = Path(__file__).resolve().parent
build = runpy.run_path(str(scripts/'build-desktop-picker-1312.py'))
exercise = runpy.run_path(str(scripts/'fresh-apps-ui.py'))['exercise']
previous = Path('/Volumes/Seagate/ZunoOS-managed-alpha-1.3.11-qemu-r1/media')


def preflight(arch, phase, *, location=None, refusal_parent=None, refusal_media=None):
    root = build['bulk']/arch
    refused = phase == 'unsigned-check'
    boot = phase == 'control-boot'
    slot, version = ('B', '1.3.11') if boot else ('A', '1.3.12')
    filename = 'construction.raucb' if refused else 'managed-alpha-update.raucb'
    folder = root/'artifacts'/arch if refused else previous/arch

    parent = 'signed-control' if boot else 'preview'
    if refusal_parent is not None:
        if not refused or refusal_media is None:
            raise ValueError('Expected the signed 1.3.12 B refusal test')
        parent, folder = str(refusal_parent), refusal_media
        slot, version = 'B', '1.3.12'

    def check(ui):
        ui.event('SYSTEM_SNAPSHOT valid=1', lambda: ui.q.key('f12'))
        if f'version={version} slot={slot}' not in ui.guest.wait('\n').decode():
            raise RuntimeError('Incorrect running candidate')
        if version not in ui.snap('system'):
            raise RuntimeError('Incorrect displayed version')
        if not boot:
            ui.event('ZUNO_UPDATE_UI FILES count=1', lambda: ui.q.key('u'))
            ui.q.key('ret')
            time.sleep(.5)
            if filename not in ui.snap('review').lower():
                raise RuntimeError('Unexpected selection')
            ui.event('ZUNO_UPDATE_UI SUBMITTED', lambda: ui.q.key('ret'))
            if refused:
                ui.guest.wait('cms-chain-signature-time-crl', timeout=650)
                ui.guest.wait('TRUST_REFUSED inactive_slot_untouched=1', timeout=120)
            else:
                ui.guest.wait('ZUNO_TRUST VERIFIED manifest_sha256=', timeout=650)
                ui.guest.wait('INSTALL_WORKER_COMPLETE verified_exit=0', timeout=450)
            expected = b'ZUNO_UPDATE_UI REFUSED' if refused else b'ZUNO_UPDATE_UI READY'
            deadline = time.monotonic() + 150
            while time.monotonic() < deadline:
                ui.event('ZUNO_DESKTOP CONTROL_REPLY', lambda: ui.q.key('r'))
                if expected in ui.guest.log.read_bytes():
                    break
                time.sleep(1)
            else:
                raise RuntimeError('Desktop did not display terminal update status')
            result = ui.snap('result').lower()
            if refused and 'update refused or failed' not in result:
                raise RuntimeError('Incorrect visible refusal')
            ui.event('SYSTEM_SNAPSHOT valid=1', lambda: ui.q.key('esc'))
        ui.q.key('esc')
        time.sleep(.5)

    exercise(arch, 'desktop', phase, parent, 'reboot',
             location=location or (build['bulk'], build['report']), workflow=check,
             expected_slot=slot, expected_version=version, update_folder=None if boot else folder)


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('arch', choices=['amd64', 'arm64'])
    p.add_argument('phase', choices=['unsigned-check', 'signed-control', 'control-boot'])
    preflight(**vars(p.parse_args()))
