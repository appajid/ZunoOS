"""Check ordinary desktop boots on either side of the operator-assisted update."""
import argparse
import json
import os
from pathlib import Path
import runpy
import time

scripts = Path(__file__).resolve().parent
install = runpy.run_path(str(scripts/'rehearse-1311-clean-install.py'))
qa = runpy.run_path(str(scripts/'test-fresh-retention-ab.py'))
bulk, reports, package = (install[k] for k in ('BULK', 'REPORT', 'PACKAGE'))


def run(arch, phase):
    os.umask(0o077)
    verified = json.loads((reports/'host-verification.txt').read_bytes())
    if verified != {'candidate':'managed-alpha-1-3-11-qemu-storage-r1','verified_artifacts':9}:
        raise RuntimeError('Unexpected package')
    disks, out = bulk/arch, reports/arch
    if phase == 'stage':
        inputs = reports.parent/'fresh-recovery-1311-r1/Verified-inputs.json'
        expected = json.loads(inputs.read_bytes())['architectures'][arch]
        keys = json.loads((scripts.parent/'config/c2-credentials.local.json').read_bytes())[arch]
        manifest = qa['reports']/arch/'update-manifest.raucm'
        if install['support']['sha'](manifest) != expected['manifest_sha256']:
            raise ValueError('Manifest does not match the expected signature input')
        qa['control'](arch, disks/'desktop-A.qcow2', disks/'updated.qcow2', out/'stage',
                      'A', expected, keys, package_media=package/'media'/arch)
        return
    slot = phase
    version = '1.3.10' if slot == 'A' else '1.3.11'
    def workflow(ui):
        ui.snap('desktop')
        ui.event('SYSTEM_SNAPSHOT valid=1', lambda:ui.q.key('f12'))
        snapshot = ui.guest.wait('\n').decode().strip()
        if f'version={version} slot={slot}' not in snapshot:
            raise RuntimeError('Unexpected System details '+snapshot)
        ui.snap('system')
        ui.q.key('esc')
        time.sleep(.5)
    qa['qa']['desktop']['exercise'](arch, 'desktop', 'desktop-'+slot, 'installed' if slot=='A' else 'updated',
                                    'reboot', location=(bulk,reports), workflow=workflow,
                                    expected_slot=slot, expected_version=version)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('arch', choices=['amd64','arm64'])
    parser.add_argument('phase', choices=['A','stage','B'])
    run(**vars(parser.parse_args()))
