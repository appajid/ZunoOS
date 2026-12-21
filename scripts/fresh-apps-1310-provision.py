"""Create a fresh QA installation via the read-only signed 1.3.10 rescue."""
from pathlib import Path
import argparse
import json
import os
import re
import runpy
import subprocess
import tempfile

scripts=Path(__file__).resolve().parent
repo=scripts.parent
h=runpy.run_path(str(scripts/'prepare-1310-admission-rescue.py'))
previous=runpy.run_path(str(scripts/'run-rc2-signed.py'))
bulk=Path('/Volumes/Seagate/ZunoOS-fresh-apps-1310-r1')
report=h['build']/'fresh-apps-1310-r1'

def provision(arch):
    os.umask(0o077)
    out=report/arch/'provision-r2'
    work=bulk/arch
    out.mkdir(parents=True)
    work.mkdir(parents=True,exist_ok=True)
    if (work/"fresh.raw").exists():raise FileExistsError(work/"fresh.raw")
    root,root_sha,update=h['authenticate'](arch)
    case=h['evidence']/arch/('signed-rescue-2' if arch=='amd64' else 'signed-rescue-4')
    image_info=json.loads((case/'standalone.json').read_bytes())
    rescue=Path(image_info['file'])
    h['require'](h['digest'](rescue)==image_info['sha256'],'Rescue media changed')
    keys=json.loads((repo/'config/c2-credentials.local.json').read_bytes())[arch]
    size=(previous['BASES']/arch/'fresh-installed.img').stat().st_size
    disk=work/'fresh.raw'
    with tempfile.TemporaryDirectory(dir=work) as temp:
        tmp=Path(temp)
        dest=tmp/'installed.raw'
        with dest.open('xb') as fd:fd.truncate(size)
        ws=tmp/'work.qcow2'
        previous['overlay'](previous['BUILD']/arch/'signed-rescue-work.img',ws)
        (tmp/'rescue-template-pin.txt').symlink_to(h['evidence']/'Offline-Signing'/f'{arch}-rescue-template-pin.txt')
        (tmp/'managed-alpha.squashfs').symlink_to(root)
        log=out/'rescue.log'
        g=h['guest_api']['Guest'](arch,rescue,log,tmp,['-drive',f'file={ws},format=qcow2,if=virtio,discard=unmap','-drive',f'file={dest},format=raw,if=virtio,discard=unmap,detect-zeroes=unmap'],readonly=True,prioritize_os_disk=True)
        try:
            g.wait('ZUNO_RESCUE# ')
            g.send("stty -echo; echo FRESH_''READY")
            g.wait('FRESH_READY')
            h['guest_api']['provision_from_signed_rescue'](g,arch,tmp,keys,expected_version='1.3.10')
            g.send(f'test "$(blockdev --getro /dev/vda)" = 1 && test "$(blockdev --getsize64 /dev/vdc)" = {size} && '
                   f'test "$(stat -c %s /work/managed-alpha.img)" = {size} && dd if=/work/managed-alpha.img of=/dev/vdc bs=4M conv=fsync status=none && '
                   'sha256sum /work/managed-alpha.img > /run/export.sha && cat /run/export.sha && echo FRESH_EXPORT_DONE')
            exported=g.wait('FRESH_EXPORT_DONE',timeout=1200)
            expected=re.search(rb'([0-9a-f]{64})  /work/managed-alpha\.img\r?\n',exported)[1].decode()
            g.shutdown('sync; umount /work && poweroff -f')
        finally:
            g.close()
            previous['credentials_absent'](log,keys)
        h['require'](h['digest'](dest)==expected,'Export differs from installation')
        dest.chmod(0o400)
        dest.rename(disk)
    (out/'verification.json').write_text(json.dumps(dict(architecture=arch,version='1.3.10',fresh_disk_sha256=expected,
        source_rescue_sha256=image_info['sha256'],root_sha256=root_sha,slot_hashes_verified=['A','B'],
        bytes=size,log_sha256=h['digest'](log)),indent=2)+'\n')

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('arch',choices=['amd64','arm64'])
    provision(p.parse_args().arch)
