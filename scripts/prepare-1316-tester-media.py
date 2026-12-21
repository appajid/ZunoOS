"""Stage only the signed installer media for the 1.3.16 QEMU test release."""
import hashlib
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile

scripts=Path(__file__).resolve().parent
candidate=runpy.run_path(str(scripts/'android-installer-candidate.py'))
require,sha,bulk,work,package=(candidate[k] for k in ('require','sha','bulk','reports','release'))
package=package['package']
stage=bulk/'tester-media'
logs=work/'tester-media'


def pack(arch):
    candidate['source_info'](arch)
    name='media/'+arch+'/managed-alpha-rescue.img'
    raw=package/name
    row,=[r for r in json.loads((package/'release-index.json').read_bytes())['artifacts'] if r['path']==name]
    label='x86-64' if arch=='amd64' else 'arm64'
    target=stage/f'ZunoOS-{label}-QEMU-installer-1.3.10-picker.img.zst'
    require(raw.is_file() and not raw.is_symlink() and not raw.stat().st_mode & 0o222,'Frozen rescue image')
    for folder in (stage,logs):
        folder.mkdir(exist_ok=True)
    require(not target.exists() and not (logs/(arch+'.json')).exists(),'No replacement of test assets')
    with tempfile.TemporaryDirectory(dir=stage) as tmp:
        compressed=Path(tmp)/target.name
        subprocess.run(['zstd','-q','-T2','-3','--check','-o',compressed,raw],check=True)
        require(compressed.stat().st_size<2**31,'Compressed size')
        print(arch,'compressed',compressed.stat().st_size,flush=True)
        with subprocess.Popen(['zstd','-dc',compressed],stdout=subprocess.PIPE) as proc:
            digest=hashlib.file_digest(proc.stdout,'sha256').hexdigest()
            require(proc.wait()==0 and digest==row['sha256'],'Installer readback against authenticated package')
        receipt=dict(architecture=arch,installer='1.3.10',release_index=sha(package/'release-index.json'),
                     uncompressed_sha256=digest,uncompressed_bytes=raw.stat().st_size,
                     asset=target.name,compressed_sha256=sha(compressed),compressed_bytes=compressed.stat().st_size)
        compressed.chmod(0o400)
        compressed.rename(target)
        (logs/(arch+'.json')).write_text(json.dumps(receipt,indent=2)+'\n')
        print(arch,'installer readback verified',flush=True)


if __name__=='__main__':
    os.umask(0o077)
    for arch in ('amd64','arm64'):
        pack(arch)
