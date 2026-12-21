"""F17 private QEMU tests. No changes to release images."""
from pathlib import Path
import os,sys,tempfile,subprocess,json,runpy,time,hashlib,re,tarfile
from f16_common import scripts,need,read,save,sha,ordered,frozen,support
os.umask(0o077)
bulk=Path('/Volumes/Seagate/ZunoOS-f17-r1')
hd=Path('/Volumes/Macintosh HD2/ZunoOS/build/f17-r1')
need(bulk.parent.is_mount() and hd.parents[2].is_mount(),'required volumes')
original_hd,original_bulk=hd,bulk
if os.environ.get('F17_SERIAL')=='1':
    hd=hd.with_name('f17-isolated-r1')
    bulk=bulk.with_name('ZunoOS-f17-isolated-r1')
disks=bulk/'amd64'
logs=hd/'amd64'
for p in (bulk,hd,disks,logs,bulk/'arm64',hd/'arm64'):
    need(not p.is_symlink(),'unsafe output')
    p.mkdir(exist_ok=True)
tempfile.tempdir=str(bulk)
origin=bulk.parent/'ZunoOS-1316-r1-clean-rehearsal/amd64/first-update-B.qcow2'
ref=hd.parent/'managed-alpha-1316-index-r1'
package=bulk.parent/'ZunoOS-managed-alpha-1.3.16-qemu-r1'
rescue=package/'media/amd64/managed-alpha-rescue.img'
installer=hd.parent/'guided-7zip-r1/fixtures/7z2606-x64.exe'
wine=hd.parent/'desktop-app-integration-r1/r11/amd64/windows.squashfs'
rootsha='c4234cf72a0c8292e49d19077173c8b89e93d18db68c2136cab72b9ca2c4d57e'
def verify():
    p=runpy.run_path(str(scripts/'check-1313-pressure.py'))
    pins,rel,pkg,_,_=p['prior']['retry']['rollback']['clean_1316_paths']()
    need(pkg==package,'package')
    index,cms=package/'release-index.json',package/'release-index.cms'
    need(sha(index)==pins['index_pin'] and sha(cms)==pins['cms_pin'],'release')
    r=rel['r']
    r['verify']['check_index_bytes'](r['openssl'],index.read_bytes(),cms.read_bytes(),rel['trust'],rel['enrollment'])
    hashes={i['path']:i['sha256'] for i in read(index)['artifacts']}
    digest=hashes[str(rescue.relative_to(package))]
    frozen(rescue,digest)
    need(sha(wine)=='6faf9c22b8645231f389c0c7b919b9a4184cc155cd23d155f5aa02b4642d4e96','Wine')
    need(sha(installer)=='9b697f65ecc2d9b0152f5ee96d72dde522a7827690349d9307935dacf40f42ec','7-Zip')
    return dict(index=sha(index),cms=sha(cms),rescue=digest,wine=sha(wine),installer=sha(installer))
def checkdisk(d,parent):
    need(not d.is_symlink() and not d.stat().st_mode&0o222,'unfrozen')
    subprocess.run(['qemu-img','check','-q',d],check=True)
    info=json.loads(subprocess.check_output(['qemu-img','info','--output=json',d]))
    need(Path(info['full-backing-filename'])==parent and not info.get('snapshots'),'backing')
    return sha(d)
def state(g,key):
    g.send('IFS= read -r key; printf %s "$key" | cryptsetup open --key-file - /dev/vdb6 appstate && echo APP_STATE_OPEN; unset key')
    g.send(key)
    g.wait('APP_STATE_OPEN')
