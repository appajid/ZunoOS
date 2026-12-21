"""Stage read-only engineering rescue media and qualify the two installation profiles."""
import argparse
import hashlib
import json
import os
import runpy
import subprocess
import tarfile
import tempfile
from pathlib import Path

scripts=Path(__file__).resolve().parent
repo=scripts.parent
b=runpy.run_path(str(scripts/'build-storage-profiles.py'))
h=b['vm']['h']
Guest=h['guest_api']['Guest']
bulk=b['bulk']
reports=b['reports']
sha=h['digest']


def check(q,command,timeout=120):
    q.send("(set -e; "+command+"); echo STEP_RC=$?")
    q.wait('STEP_RC=',timeout=timeout)
    if q.wait('\n').strip()!=b'0':
        raise RuntimeError('Guest validation failed: '+str(q.log))


def prompt(q):
    q.wait('ZUNO_RESCUE# ')
    q.send("stty -echo; echo PRIVATE_''CONSOLE")
    q.wait('PRIVATE_CONSOLE')


def disk_args(path,fmt,serial,readonly=False):
    return ['-drive',f'file={path},if=none,id={serial},format={fmt},discard=unmap,detect-zeroes=unmap'+(',readonly=on' if readonly else ''),
            '-device',f'virtio-blk-pci,drive={serial},serial={serial}']


def stage(arch,attempt,compiler):
    build=bulk/('build-'+compiler)/'bin'/arch
    subprocess.run(['shasum','-a','256','--quiet','-c','SHA256SUMS'],cwd=build,check=True)
    sub='signed-rescue-2' if arch=='amd64' else 'signed-rescue-4'
    previous=json.loads((h['evidence']/arch/sub/'standalone.json').read_bytes())
    base=Path(previous['file'])
    if sha(base)!=previous['sha256']:raise ValueError('Base media changed')
    media=bulk/f'{arch}-rescue-{attempt}.qcow2'
    out=reports/f'{arch}-stage-{attempt}'
    out.mkdir()
    if media.exists():raise FileExistsError(media)
    subprocess.run(['qemu-img','create','-q','-f','qcow2','-F','raw','-b',base,media],check=True)
    with tempfile.TemporaryDirectory(dir=bulk) as short:
        tmp=Path(short)
        archive=tmp/'utils.tar'
        with tarfile.open(archive,'w') as tar:
            for name in ['zuno-rescue','zuno-install','zuno-provision-core','SHA256SUMS']:
                tar.add(build/name,arcname=name)
            tar.add(repo/'rescue/operator.txt',arcname='operator.txt')
        q=Guest(arch,media,out/'stage.log',tmp,disk_args(archive,'raw','tools',True),image_format='qcow2',prioritize_os_disk=True)
        try:
            prompt(q)
            check(q,'test "$(findmnt -rn -o SOURCE /)" = /dev/vda3; test "$(cat /sys/block/vdb/serial)" = tools; '
                  'mkdir /run/new; cd /run/new; tar xf /dev/vdb; sha256sum -c SHA256SUMS; '
                  'blockdev --setrw /dev/vda3; mount -o remount,rw /; '
                  'for file in zuno-rescue zuno-install zuno-provision-core; do cp "$file" "/usr/bin/$file"; chmod 755 "/usr/bin/$file"; done; '
                  'cp operator.txt /usr/share/zunoos/rescue-operator.txt; chmod 644 /usr/share/zunoos/rescue-operator.txt; cd /usr/bin; sha256sum -c /run/new/SHA256SUMS; '
                  'sync; mount -o remount,ro /; /usr/bin/zuno-rescue-verify verify-rescue-pin')
            q.shutdown('poweroff -f')
        finally:q.close()
    media.chmod(0o400)
    (out/'receipt.json').write_text(json.dumps(dict(base_sha256=previous['sha256'],tools=(build/'SHA256SUMS').read_text(),
        media=str(media),media_sha256=sha(media),engineering=True),indent=2)+'\n')


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('arch',choices=('amd64','arm64'))
    parser.add_argument('attempt')
    parser.add_argument('compiler')
    stage(**vars(parser.parse_args()))
