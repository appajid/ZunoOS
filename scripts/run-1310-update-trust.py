"""Check both signed slot policies using the candidate and a disposable test matrix."""
import argparse
import json
import os
from pathlib import Path
import runpy
import shutil
import tempfile

scripts=Path(__file__).resolve().parent
h=runpy.run_path(str(scripts/'prepare-1310-admission-rescue.py'))
trust=runpy.run_path(str(scripts/'run-rc2-trust-gate.py'))


def run(arch,attempt):
    os.umask(0o077)
    root,digest,receipt=h['authenticate'](arch)
    out=h['evidence']/arch/f'trust-{attempt}'
    out.mkdir()
    with tempfile.TemporaryDirectory(prefix=arch+'-trust-',dir=h['bulk']) as folder:
        work=Path(folder)
        data=h['build']/'notepad-ab-persistence-r1'/arch/'baseline.raw'
        disk=work/'slots.qcow2'
        trust['SIGNED']['overlay'](data,disk)
        for slot in ('A','B'):
            trust['VERSION']['write_root_slot'](data,root,disk,work,slot)
        share=work/'fixtures'
        share.mkdir()
        update=h['update']
        other='arm64' if arch=='amd64' else 'amd64'
        for name,source in [('valid',update/arch/'media/managed-alpha.raucb'),
                            ('foreign',update/arch/'construction.raucb'),
                            ('wrong-arch',update/other/'media/managed-alpha.raucb'),
                            ('damaged',update/arch/'media/managed-alpha.raucb')]:
            dest=share/(name+'.raucb')
            shutil.copyfile(source,dest)
            if name=='valid' and h['digest'](dest)!=receipt['bundle_sha256']:
                raise ValueError('Valid test input changed')
        with (share/'damaged.raucb').open('r+b') as stream:
            stream.seek(1024**2)
            byte=stream.read(1)
            stream.seek(-1,1)
            stream.write(bytes([byte[0]^1]))
        result=trust['exercise_slots'](arch,work,out,disk,root,dict(root_sha256=digest,**receipt),share,'1.3.10')
    (out/'verification.json').write_text(json.dumps(dict(architecture=arch,version='1.3.10',slots=result,
                                          root_sha256=digest,qa_boot=True),indent=2)+'\n')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('arch',choices=['amd64','arm64'])
    p.add_argument('attempt',type=int)
    run(**vars(p.parse_args()))
