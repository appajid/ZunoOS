"""Materialize a standalone QEMU rescue disk after successful signed recovery."""
import argparse
import hashlib
import json
from pathlib import Path
import runpy
import subprocess
import tempfile

scripts = Path(__file__).resolve().parent
h = runpy.run_path(str(scripts/'prepare-1310-admission-rescue.py'))


def consolidate(arch, attempt):
    evidence = h['evidence']/arch/f'signed-rescue-{attempt}'
    proof = json.loads((evidence/'verified.json').read_text())
    overlay = h['bulk']/f'{arch}-signed-rescue-{attempt}.qcow2'
    if h['digest'](overlay) != proof['overlay_sha256'] or not proof['restored_header']:
        raise ValueError('Signed recovery evidence mismatch')
    if set(proof['boots']) != {'fresh','restored'}:
        raise ValueError('Missing ordinary boots')
    destination = h['bulk']/f'{arch}-1.3.10-managed-qemu-rescue.img'
    if destination.exists():
        raise FileExistsError(destination)
    with tempfile.TemporaryDirectory(dir=h['bulk'],prefix=arch+'-flat-') as folder:
        tmp = Path(folder)/'rescue.img'
        subprocess.run(['qemu-img','convert','-f','qcow2','-O','raw','-S','4k',overlay,tmp],check=True)
        subprocess.run(['qemu-img','compare','-f','qcow2','-F','raw',overlay,tmp],check=True)
        size = json.loads(subprocess.check_output(['qemu-img','info','--output=json',overlay]))['virtual-size']
        if tmp.stat().st_size != size:
            raise ValueError('Raw export length changed')
        fingerprint = h['digest'](tmp)
        tmp.chmod(0o400)
        tmp.rename(destination)
    record = dict(architecture=arch,version='1.3.10',format='raw',file=str(destination),bytes=size,
                  sha256=fingerprint,source_qcow2_sha256=proof['overlay_sha256'],compared_all_guest_sectors=True,
                  scope='Internal QEMU rescue media. Whole-release index signature pending.')
    (evidence/'standalone.json').write_text(json.dumps(record,indent=2)+'\n')
    print(arch, fingerprint)


if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('architecture',choices=('amd64','arm64'))
    parser.add_argument('attempt',type=int)
    args=parser.parse_args()
    consolidate(args.architecture,args.attempt)
