"""Independently compare inactive slot B before refusal and after control installation."""
import argparse
import configparser
import hashlib
import json
from pathlib import Path
import runpy

scripts = Path(__file__).resolve().parent
paths = runpy.run_path(str(scripts/'build-desktop-picker-1312.py'))
hash_root = runpy.run_path(str(scripts/'audit-desktop-update-trial.py'))['hash_root']


def audit(arch):
    report = paths['report']/arch
    disks = paths['bulk']/arch
    builds = scripts.parent/'build'
    manifest = builds/'fresh-retention-ab-r1'/arch/'update-manifest.raucm'
    expected = json.loads((builds/'fresh-recovery-1311-r1/Verified-inputs.json').read_bytes())['architectures'][arch]
    if hashlib.sha256(manifest.read_bytes()).hexdigest() != expected['manifest_sha256']:
        raise ValueError('Incorrect control manifest')
    spec = configparser.ConfigParser()
    spec.read(manifest)
    checks = {}
    for label in ('preview', 'unsigned-check', 'signed-control'):
        disk = disks/(label + '.qcow2')
        if disk.stat().st_mode & 0o222:
            raise ValueError('Guest disk still writable')
        checks[label] = hash_root(disk, disks, spec.getint('image.rootfs', 'size'))
    if checks['preview'] != checks['unsigned-check']:
        raise ValueError('Refusal changed inactive slot')
    if checks['signed-control']['prefix_sha256'] != spec['image.rootfs']['sha256']:
        raise ValueError('Installed slot does not match the signed manifest')
    if checks['preview']['prefix_sha256'] == checks['signed-control']['prefix_sha256']:
        raise ValueError('Slot did not change during control install')
    (report/'slot-readback.json').write_text(json.dumps(checks, indent=2)+'\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('arch', choices=('amd64', 'arm64'))
    audit(parser.parse_args().arch)
