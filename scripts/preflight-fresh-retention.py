"""Check candidate refusal and the signed control with the native installed verifier."""
import argparse
import json
from pathlib import Path
import runpy
import tarfile
import tempfile

scripts = Path(__file__).resolve().parent
support = runpy.run_path(str(scripts/'storage-profile-rescue.py'))
host = support['h']
work = host['build'] / 'fresh-retention-ab-r1'


def test(arch, attempt):
    signed_root, root_digest, signed = host['authenticate'](arch)
    folder = work / arch
    rescue_receipt = json.loads((support['reports']/f'{arch}-stage-r2/receipt.json').read_bytes())
    rescue = Path(rescue_receipt['media'])
    assert support['sha'](rescue) == rescue_receipt['media_sha256']
    keep = host['build']/'fresh-uninstall-r1'/arch/'notepad-keep-1'
    baseline = json.loads((keep/'verified.json').read_bytes())
    disk = Path(baseline['disk'])
    assert baseline['root_sha256'] == root_digest and disk.stat().st_mode & 0o222 == 0
    log = folder/f'preflight-{attempt}.log'
    with tempfile.TemporaryDirectory(dir=folder.joinpath('root.squashfs').resolve().parent) as d:
        tmp = Path(d)
        media = tmp/'inputs.tar'
        with tarfile.open(media,'w') as tar:
            tar.add(host['update']/arch/'media/managed-alpha.raucb',arcname='control',recursive=False)
            tar.add((folder/'construction.raucb').resolve(),arcname='candidate',recursive=False)
        devices = support['disk_args'](disk,'qcow2','keep',True)+support['disk_args'](media,'raw','inputs',True)
        guest = support['Guest'](arch,rescue,log,tmp,devices,readonly=True,image_format='qcow2',prioritize_os_disk=True,memory_mib=2048)
        try:
            support['prompt'](guest)
            support['check'](guest,'test "$(cat /sys/block/vdb/serial)" = keep; test "$(blockdev --getro /dev/vdb)" = 1; '
                          'test "$(cat /sys/block/vdc/serial)" = inputs; test "$(blockdev --getro /dev/vdc)" = 1; '
                          f'test "$(head -c {signed_root.stat().st_size} /dev/vdb4 | sha256sum | cut -c1-64)" = {root_digest}; '
                          'mkdir /run/os; mount -t squashfs -o ro /dev/vdb4 /run/os; cd /run/os; '
                          'test "$(cat usr/lib/zunoos/system-version)" = 1.3.10; '
                          'mount -t tmpfs -o size=640m tmpfs state; mkdir -m 700 state/rauc; '
                          'mount --bind /dev dev; mount --bind /proc proc; mount --bind /sys sys; '
                          'mount -t tmpfs tmpfs run; mount -t tmpfs tmpfs tmp',450)
            support['check'](guest,'test -x /run/os/usr/sbin/chroot')
            for label in ['control','candidate']:
                status = '0' if label=='control' else '2'
                expected = ('ZUNO_TRUST VERIFIED manifest_sha256='+signed['manifest_sha256']+' payload_verity=1'
                            if label=='control' else 'cms-chain-signature-time-crl')
                # The temporary staging area is in guest RAM. The installed disk stays read-only.
                support['check'](guest,f'cd /run/os; umask 077; tar xOf /dev/vdc {label} >state/rauc/local-candidate.raucb; '
                              'rc=0; /run/os/usr/sbin/chroot . /usr/lib/zunoos/zuno-trust verify-staged >run/result 2>&1 || rc=$?; '
                              f'cat run/result; test "$rc" = {status}; grep -F "{expected}" run/result; '
                              f'echo NATIVE_{label.upper()}_CHECK_OK',600)
            guest.shutdown('poweroff -f')
        finally:
            guest.close()
    print(arch,'production signature accepted for control and construction envelope refused',flush=True)


if __name__ == '__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('arch',choices=['amd64','arm64'])
    parser.add_argument('attempt')
    test(**vars(parser.parse_args()))
