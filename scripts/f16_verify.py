"""Confirm the rescue media and separately identify the development image."""
import configparser,json, os, runpy, subprocess, sys, tempfile
from pathlib import Path
os.umask(0o077)
build="1"
if not build.isdigit(): raise ValueError('build ID')
scripts=Path(__file__).resolve().parent
sys.path.insert(0,str(scripts))
bulk=Path('/Volumes/Seagate/ZunoOS-f16-r1')
reports=Path('/Volumes/Macintosh HD2/ZunoOS/build/f16-r1')
if not bulk.parent.is_mount() or not reports.parents[2].is_mount(): raise RuntimeError('Storage absent')
tempfile.tempdir=str(bulk)
p=runpy.run_path(str(scripts/'check-1313-pressure.py'))
pins,rel,package,_,_=p['prior']['retry']['rollback']['clean_1316_paths']()
sha,read,require=p['sha'],p['read'],p['require']
index,cms=package/'release-index.json',package/'release-index.cms'
require(sha(index)==pins['index_pin'] and sha(cms)==pins['cms_pin'],'release pins')
r=rel['r']
r['verify']['check_index_bytes'](r['openssl'],index.read_bytes(),cms.read_bytes(),rel['trust'],rel['enrollment'])
inventory=package/'inventory/source-inventory.json'
require(sha(inventory)==read(index)['source_inventory_sha256'],'signed inventory')
spec=read(inventory)['architectures']['arm64']
root=runpy.run_path(str(scripts/'audit-desktop-update-trial.py'))['hash_root']

prior=reports.parent/'f15-r1'
stock=bulk.parent/'ZunoOS-f15-r1/arm64/keep-cold-2.qcow2'
require(sha(prior/'SHA256SUMS')=='c3ce28f8e28d076a7e97d46eac8e97b75bf2dbd0d0cd0bb4004f70a3c70c4965','F15 files')
subprocess.run(['shasum','-a','256','--quiet','-c','SHA256SUMS'],cwd=prior,check=True)
require(sha(stock)==read(prior/'arm64/keep-cold-2/result.json')['disk'] and not stock.stat().st_mode&0o222,'F15 disk')
prior_b_hash=read(prior/'arm64/audit-2/verified.json')['system']['B']['partition_sha256']
base=read(prior/'build-1/artifacts.json')['preview.squashfs']
folder=reports/('build-'+build)
storage=bulk/folder.name
preview=storage/'preview.qcow2'
art=storage/'artifacts'
bundle=art/'construction.raucb'
version='1.3.18'
arch='arm64'
rescue=package/'media/arm64/managed-alpha-rescue.img'
entry,=[x for x in read(index)['artifacts'] if x['path']=='media/arm64/managed-alpha-rescue.img']
require(sha(rescue)==entry['sha256'],'Rescue media')
vm=runpy.run_path(str(scripts/'check-1313-candidate-bundle.py'))['vm']
def verify():
    proof=read(folder/'artifacts.json')
    for name,item in proof.items():
        f=preview if name==preview.name else art/name
        require(sha(f)==item['sha256'] and not f.stat().st_mode&0o222,name)
    require(sha(art/'update-manifest.raucm')==sha(folder/'update-manifest.raucm'),'manifest readback')
    require(Path(json.loads(subprocess.check_output(['qemu-img','info','--output=json',preview]))['full-backing-filename'])==stock,'child')
    print('F15 evidence and F16 artifacts OK')
    image=proof['preview.squashfs']
    a=root(preview,bulk,base['bytes'],'A')
    b=root(preview,bulk,image['bytes'],'B')
    require(a['prefix_sha256']==base['sha256'] and a['partition_sha256']==read(prior/'arm64/audit-2/verified.json')['system']['A']['partition_sha256'],'F15 preserved')
    require(b['prefix_sha256']==image['sha256'] and b['partition_sha256']+'  /dev/vdb5' in (folder/'assembly.log').read_text(errors='replace'),'candidate B')
    print('GPT readback OK',a,b)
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
    out=folder/sys.argv[1]
    triplet, loader = ('x86_64-linux-gnu','ld-linux-x86-64.so.2') if arch=='amd64' else ('aarch64-linux-gnu','ld-linux-aarch64.so.1')
    lib = '/run/stock/usr/lib/'+triplet
    out.mkdir()
    with tempfile.TemporaryDirectory(dir=bulk) as tmp:
        require(stock.is_file() and not stock.stat().st_mode & 0o222,'Frozen F15 installation')
        drives = vm['disk_args'](bundle,'raw','candidate',True)+vm['disk_args'](stock,'qcow2','release',True)
        guest = vm['Guest'](arch,rescue,out/'boot.log',Path(tmp),drives,
                            readonly=True,prioritize_os_disk=True)
        try:
            vm['prompt'](guest)
            vm['check'](guest,'test "$(cat /sys/block/vdb/serial)" = candidate; test "$(blockdev --getro /dev/vdb)" = 1; '
                        'test "$(cat /sys/block/vdc/serial)" = release; test "$(blockdev --getro /dev/vdc)" = 1; '
                        f'echo "{prior_b_hash}  /dev/vdc5" | sha256sum -c; '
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
    require(image_hash==b['prefix_sha256'] and cfg.getint('image.rootfs','size')==image['bytes'],'manifest root')
    record=dict(arch=arch,version=version,A=a,B=b,manifest=sha(folder/'update-manifest.raucm'),construction=sha(bundle),rescue=sha(rescue),preview=sha(preview),verity=root_hash)
    with (out/'verified.tmp').open('x') as f:json.dump(record,f,indent=2)
    (out/'verified.tmp').rename(out/'verified.json')
    print('F16 verity, embedded file and root match')
if __name__=='__main__':
    import re
    require(re.fullmatch('audit-[0-9]+',sys.argv[1]),'audit name')
    verify()
