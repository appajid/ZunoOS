"""Boot the installer, then exercise 1.3.10 A -> 1.3.16 B from its frozen clean install."""
from pathlib import Path
import os
import runpy
import shutil
import sys

scripts=Path(__file__).resolve().parent
signed=runpy.run_path(str(scripts/'check-signed-1316-notepad.py'))
installer=runpy.run_path(str(scripts/'package-picker-installer-1312.py'))
read,write,require,bulk,work,sha=(signed[k] for k in ('read','write','require','bulk','work','sha'))
out=work/'tester-media'
stage=bulk/'tester-media'
tests=bulk/'tester-tests'


def run(arch):
    signed['candidate']['source_info'](arch)
    receipt=read(out/(arch+'.json'))
    proof=signed['check_proof'](arch)
    package=signed['gate']['package']
    source=package/'media'/arch/'managed-alpha-rescue.img'
    row,=[r for r in read(package/'release-index.json')['artifacts'] if r['path']==f'media/{arch}/managed-alpha-rescue.img']
    require(row['sha256']==receipt['uncompressed_sha256'] and sha(stage/receipt['asset'])==receipt['compressed_sha256'],
            'Installer identity')
    installer['boot_installer'](arch,media_package=package,report_dir=out)
    print(arch,'booted installer and verified signed template',flush=True)
    label='x86-64' if arch=='amd64' else arch
    update=stage/f'ZunoOS-{label}-1.3.16.raucb'
    with update.open('xb') as dest, (bulk/arch/'media/managed-alpha.raucb').open('rb') as src:
        shutil.copyfileobj(src,dest,1024*1024)
    update.chmod(0o400)
    require(sha(update)==proof['bundle_sha256'],'Signed update readback')
    media=tests/'media'/arch
    media.mkdir(parents=True)
    os.link(update,media/'managed-alpha-update.raucb')
    folder=tests/arch
    folder.mkdir()
    (out/arch).mkdir()
    parent=installer['picker']['bulk']/'signed-clean'/arch/'installed.qcow2'
    require(parent.is_file() and not parent.stat().st_mode & 0o222,'Frozen clean-installed desktop')
    (folder/'clean-A.qcow2').symlink_to(parent)
    installer['picker']['desktop'](arch,'clean-A','first',location=(tests,out),media_package=tests,
        update_manifest=proof['manifest_sha256'],updated_version='1.3.16')
    manifest=signed['config'](work/arch/'update-manifest.raucm')
    root=signed['hash_root'](folder/'first-B.qcow2',folder,manifest.getint('image.rootfs','size'),'B')
    require(root['prefix_sha256']==manifest['image.rootfs']['sha256'],'B readback')
    write(out/arch/'result.json',dict(arch=arch,asset=update.name,proof=proof,root=root,clean_parent=str(parent)))
    print(arch,'clean 1.3.10 to signed 1.3.16 verified',flush=True)


if __name__=='__main__':
    os.umask(0o077)
    for arch in sys.argv[1:]:
        require(arch in ('amd64','arm64'),'Architecture')
        run(arch)
