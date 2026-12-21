"""Validate the construction bundle against the proposed signing input inside signed rescue."""
import argparse
import configparser
import json
import os
from pathlib import Path
import runpy
import subprocess
import tempfile

scripts = Path(__file__).resolve().parent
gate = runpy.run_path(str(scripts/'check-1312-r2-dpkg-backup.py'))
session, release, require = (gate[k] for k in ('session','release','require'))
vm = session['retry']['rollback']['trial']['support']


def run(arch, full_personal=False, android_registration=False, android_installer=False):
    bulk, reports = gate['candidate_paths']()
    version = '1.3.13'
    source_release = release
    stock = session['bulk']/arch/'session-1.qcow2'
    if android_registration or android_installer:
        candidate = runpy.run_path(str(scripts/('android-installer-candidate.py' if android_installer else 'android-registration-candidate.py')))
        bulk, reports, version, source_release = (candidate[k] for k in ('bulk','reports','version','release'))
        stock, signed_hash = candidate['source_info'](arch)
    elif full_personal:
        personal = runpy.run_path(str(scripts/'check-1313-full-personal.py'))
        version = '1.3.14'
        source_release = personal['release']
        signed_hash = personal['boots']['verified_source'](arch)[0]['partition_sha256']
        bulk = personal['bulk'].parent/'ZunoOS-full-personal-1314-r1'
        reports = personal['reports'].parents[1]/'full-personal-1314-r1'
        stock = personal['bulk']/arch/'cold-2.qcow2'
    else:
        signed_hash = session['authenticated_slot_b_digest'](arch)
    folder = reports/arch
    rescue = source_release['package']/'media'/arch/'managed-alpha-rescue.img'
    index = json.loads((source_release['package']/'release-index.json').read_bytes())
    entry, = [row for row in index['artifacts'] if row['path']==rescue.relative_to(source_release['package']).as_posix()]
    require(release['sha'](rescue)==entry['sha256'], 'Rescue media identity')
    bundle = (folder/'construction.raucb').resolve(strict=True)
    with bundle.open('rb') as stream:
        end = stream.seek(-8,os.SEEK_END)
        size = int.from_bytes(stream.read(8),'big')
        require(0<size<=65536, 'CMS footer size')
        stream.seek(end-size)
        cms = stream.read(size)
    manifest = (folder/'update-manifest.raucm').read_bytes()
    decoded = subprocess.check_output(['/opt/homebrew/opt/openssl@3/bin/openssl','cms','-verify','-binary',
                                      '-inform','DER','-noverify'],input=cms)
    require(decoded==manifest,'Construction envelope signature and embedded manifest bytes')
    cfg = configparser.ConfigParser()
    cfg.read_string(manifest.decode())
    require(cfg['bundle']['format']=='verity' and cfg['update']['version']==version and
            cfg['update']['compatible']==f'zunoos-managed-alpha-{arch}-update','Candidate identity')
    salt, root_hash = (cfg['bundle'][k] for k in ('verity-salt','verity-hash'))
    image_hash = cfg['image.rootfs']['sha256']
    for digest in [salt, root_hash, image_hash]:
        require(len(bytes.fromhex(digest))==32 and len(digest)==64,'Digest format')
    data_bytes = end-size-int(cfg['bundle']['verity-size'])
    require(data_bytes>0 and data_bytes%4096==0, 'Verity layout')
    out=folder/'bundle-audit'
    triplet, loader = ('x86_64-linux-gnu','ld-linux-x86-64.so.2') if arch=='amd64' else ('aarch64-linux-gnu','ld-linux-aarch64.so.1')
    lib = '/run/stock/usr/lib/'+triplet
    out.mkdir()
    with tempfile.TemporaryDirectory() as tmp:
        require(stock.is_file() and not stock.stat().st_mode & 0o222,'Frozen signed installation')
        drives = vm['disk_args'](bundle,'raw','candidate',True)+vm['disk_args'](stock,'qcow2','release',True)
        guest = vm['Guest'](arch,rescue,out/'boot.log',Path(tmp),drives,
                            readonly=True,prioritize_os_disk=True)
        try:
            vm['prompt'](guest)
            vm['check'](guest,'test "$(cat /sys/block/vdb/serial)" = candidate; test "$(blockdev --getro /dev/vdb)" = 1; '
                        'test "$(cat /sys/block/vdc/serial)" = release; test "$(blockdev --getro /dev/vdc)" = 1; '
                        f'echo "{signed_hash}  /dev/vdc5" | sha256sum -c; '
                        'mkdir /run/stock; mount -t squashfs -o ro /dev/vdc5 /run/stock; '
                        f'{lib}/{loader} --library-path {lib} /run/stock/usr/sbin/veritysetup verify --no-superblock --hash-offset {data_bytes} --data-blocks {data_bytes//4096} '
                        f'--data-block-size 4096 --hash-block-size 4096 --hash sha256 --salt {salt} /dev/vdb /dev/vdb {root_hash}; '
                        'echo CANDIDATE_VERITY_OK',timeout=600)
            vm['check'](guest,'mkdir /run/candidate; mount -t squashfs -o ro /dev/vdb /run/candidate; '
                        'cd /run/candidate; test -f rootfs.squashfs; '
                        f'test "$(stat -c %s rootfs.squashfs)" = {cfg.getint("image.rootfs","size")}; '
                        f'echo "{image_hash}  rootfs.squashfs" | sha256sum -c; cd /; umount /run/candidate',timeout=400)
            guest.shutdown('poweroff -f')
        finally:
            guest.close()
    extra = {}
    if not full_personal and not android_registration and not android_installer:
        # Submit the temporary envelope through the stock, signed 1.3.12 desktop picker.
        parent = session['bulk']/arch/'session-1'
        picker = runpy.run_path(str(scripts/'check-desktop-picker-1312.py'))
        picker['preflight'](arch, 'unsigned-check', location=(bulk,reports),
                            refusal_parent=parent, refusal_media=bundle.parent)
        hash_root = session['retry']['rollback']['trial']['hash_root']
        original_a = hash_root(parent.with_suffix('.qcow2'),bulk/arch,0,'A')
        refused_a = hash_root(bulk/arch/'unsigned-check.qcow2',bulk/arch,0,'A')
        require(original_a == refused_a and refused_a['bytes'] == 2**30, 'Inactive slot changed on refusal')
        extra['refused_slot_A'] = refused_a['partition_sha256']
    (out/'verified.json').write_text(json.dumps(dict(bundle_sha256=release['sha'](bundle),
        manifest_sha256=release['sha'](folder/'update-manifest.raucm'), image_sha256=image_hash,
        rescue_sha256=entry['sha256'],verity_root=root_hash,**extra),indent=2)+'\n')


if __name__ == '__main__':
    os.umask(0o077)
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('arch',choices=['amd64','arm64'])
    mode=parser.add_mutually_exclusive_group()
    mode.add_argument('--android-installer',action='store_true')
    mode.add_argument('--android-registration',action='store_true')
    mode.add_argument('--full-personal',action='store_true')
    run(**vars(parser.parse_args()))
