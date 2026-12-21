"""Verify signed bytes on slot B and the original picker root after returning to A."""
import argparse
import configparser
import hashlib
import json
from pathlib import Path
import runpy

scripts = Path(__file__).resolve().parent
cfg = runpy.run_path(str(scripts/'build-desktop-picker-1312.py'))
hash_root = runpy.run_path(str(scripts/'audit-desktop-update-trial.py'))['hash_root']


def audit(arch):
    release = cfg['report']
    base = cfg['bulk']/'signed-tests'/arch
    out = release/'signed-tests'/arch
    signed = json.loads((release/'signed-bundle-verification.json').read_bytes())['architectures'][arch]
    manifest = release/arch/'update-manifest.raucm'
    if hashlib.sha256(manifest.read_bytes()).hexdigest() != signed['manifest_sha256']:
        raise ValueError('Unexpected signed manifest')
    spec = configparser.ConfigParser()
    spec.read(manifest)
    image = spec['image.rootfs']
    prior = json.loads((scripts.parent/'build/desktop-update-r1/Verified-results.json').read_bytes())['architectures'][arch]
    original_image = cfg['trial']['bulk']/arch/'r2/root/trial.squashfs'
    expected = {'A': (original_image.stat().st_size, prior['engineering_slot_A_sha256']),
                'B': (int(image['size']), image['sha256'])}
    checks = {}
    for phase, slot in [('install','B'), ('restored','A'), ('restored','B')]:
        disk = base/(phase+'.qcow2')
        if disk.stat().st_mode & 0o222:
            raise ValueError('Guest disk still writable')
        size, digest = expected[slot]
        record = hash_root(disk, base, size, slot)
        if record['prefix_sha256'] != digest:
            raise ValueError(f'{phase} slot {slot} payload mismatch')
        checks[f'{phase}-{slot}'] = record
    if checks['install-B'] != checks['restored-B']:
        raise ValueError('Slot B changed since installation')
    (out/'slot-readback.json').write_text(json.dumps(checks, indent=2)+'\n')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('arch',choices=('amd64','arm64'))
    audit(parser.parse_args().arch)
