"""Test a normal installation, bound header recovery and cold graphical login."""
import argparse
import json
import os
import re
import runpy
import secrets
import subprocess
import tempfile
from pathlib import Path

scripts=Path(__file__).resolve().parent
s=runpy.run_path(str(scripts/'storage-profile-rescue.py'))
h=s['h']
previous=runpy.run_path(str(scripts/'verify-1310-signed-rescue.py'))


def test(arch,profile,attempt,stage):
    os.umask(0o077)
    desktop=profile=='desktop'
    size=(8900 if desktop else 2756)<<20
    state=(6656 if desktop else 512)<<20
    root,digest,_=h['authenticate'](arch)
    proof=json.loads((s['reports']/f'{arch}-stage-{stage}'/'receipt.json').read_bytes())
    media=Path(proof['media'])
    if s['sha'](media)!=proof['media_sha256']:raise ValueError('staged media digest')
    label=f'{arch}-{profile}-{attempt}'
    out=s['reports']/label
    out.mkdir()
    work=s['bulk']/label
    work.mkdir()
    keys={role:secrets.token_hex(16) for role in ('disk','recovery','login')}
    # Independent empty guest disks. The workspace is never host mounted.
    ws=work/'workspace.qcow2'
    exported=work/'recovered.qcow2'
    for path,capacity in [(ws,24<<30),(exported,size)]:
        subprocess.run(['qemu-img','create','-q','-f','qcow2',path,str(capacity)],check=True)
    with tempfile.TemporaryDirectory(dir=work) as name:
        tmp=Path(name)
        (tmp/'rescue-template-pin.txt').symlink_to(h['evidence']/'Offline-Signing'/f'{arch}-rescue-template-pin.txt')
        (tmp/'managed-alpha.squashfs').symlink_to(root)
        log=out/'rescue.log'
        dev=s['disk_args'](ws,'qcow2','storage-work')+s['disk_args'](exported,'qcow2','storage-export')
        q=s['Guest'](arch,media,log,tmp,dev,readonly=True,image_format='qcow2',prioritize_os_disk=True,memory_mib=1536)
        try:
            s['prompt'](q)
            s['check'](q,'test "$(cat /sys/block/vdb/serial)" = storage-work; '
                        'test "$(blockdev --getsize64 /dev/vdb)" = 25769803776; test "$(blockdev --getro /dev/vda)" = 1; '
                        'test -z "$(blkid /dev/vdb)"; mkfs.ext4 -q -m 0 -L ZUNOWORK /dev/vdb; mount /dev/vdb /work')
            h['guest_api']['provision_from_signed_rescue'](q,arch,tmp,keys,expected_version='1.3.10',desktop_storage=desktop)
            q.send("cat > /run/storage-test.sh <<'END_TEST'\n"+(scripts/'test-storage-profile.sh').read_text()+"END_TEST")
            q.send(f'sh /run/storage-test.sh {size} {state}; echo STORAGE_TEST_EXIT=$?')
            q.wait('STORAGE_TEST_UNLOCK')
            q.send(keys['disk'])
            q.wait('STORAGE_RECOVERY_UNLOCK',timeout=3600)
            q.send(keys['recovery'])
            result=q.wait('STORAGE_TEST_EXIT=',timeout=1800)
            if q.wait('\n').strip()!=b'0' or b'STORAGE_RECOVERY_PASSED' not in result:
                raise RuntimeError('Recovery evidence incomplete')
            q.shutdown('sync; umount /work && poweroff -f')
        finally:
            q.close()
            previous['signed']['credentials_absent'](log,keys)
        exported.chmod(0o400)
        child=tmp/'boot.qcow2'
        subprocess.run(['qemu-img','create','-q','-f','qcow2','-F','qcow2','-b',exported,child],check=True)
        boot=previous['boot_desktop'](arch,child,tmp,out,'recovered','recovery',keys)
    trace=log.read_bytes()
    (out/'verified.json').write_text(json.dumps(dict(architecture=arch,profile=profile,image_bytes=size,
        state_bytes=state,free_kib=int(re.search(rb'STORAGE_AVAILABLE_KIB=(\d+)',trace)[1]),
        signed_root_sha256=digest,boot=boot,sentinel_sha256=re.search(rb'STORAGE_SENTINEL_SHA256=([0-9a-f]{64})',trace)[1].decode(),
        pinned_template=True,root_slots_verified=['A','B'],bad_binding_refused=True,source_header_destroyed=True,
        non_header_bytes_compared=True,export_readback=True,serial_sha256=s['sha'](log)),indent=2)+'\n')


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('arch',choices=['arm64','amd64'])
    p.add_argument('profile',choices=['desktop','factory'])
    p.add_argument('attempt')
    p.add_argument('stage')
    test(**vars(p.parse_args()))
