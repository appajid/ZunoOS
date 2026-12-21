"""F12 uses the clean 1.3.16 installation, independent of the F7 Windows test disks."""
import subprocess,tempfile,runpy,json
from pathlib import Path
import f10_common as ref
from f10_common import scripts,need,read,save,sha,frozen,ordered,disk_check,media,proof,prior,rescue,source,support
hd=ref.hd.parent/'f12-r1'
bulk=ref.bulk.parent/'ZunoOS-f12-r1'
need(hd.parents[2].is_mount() and bulk.parent.is_mount() and not (hd.is_symlink() or bulk.is_symlink()),'volumes')
tempfile.tempdir=str(bulk)
logs,disks=hd/'arm64',bulk/'arm64'
start=bulk.parent/'ZunoOS-1316-r1-clean-rehearsal/arm64/first-update-B.qcow2'
clean=hd.parent/'managed-alpha-1316-index-r1/clean-install'
roots=dict(A=ref.roots['A'],B=read(clean/'arm64/result.json')['root_readback'])
pack=bulk.parent/'ZunoOS-f6-r1/build-1/artifacts/zuno-fex-wine-1-arm64.squashfs'
pin='99bcab9c465461ab9c6c7acf151308e93ad3efcea8c9ec26265f29b238ec3cba'
exe=bulk.parent/'ZunoOS-f5-r1/payload/7z2606-x64.exe'
exe_pin='9b697f65ecc2d9b0152f5ee96d72dde522a7827690349d9307935dacf40f42ec'
fm='a12710799d5cb9b3076b86dd0f92d4a503b7062bc3efac62b7f4cb8a74e05931'
def last(name):
    record,=logs.glob(name+'-*/result.json')
    data=read(record)
    disk=disks/(record.parent.name+'.qcow2')
    frozen(disk,data['disk'])
    return disk,data
def verify():
    need(sha(clean/'Evidence-SHA256SUMS')=='6062dd903de27d20ea0e8aacedca67598ea94ba155e87ee7d5a5ae1c3b8d3ce0','clean inventory')
    subprocess.run(['shasum','-a','256','--quiet','-c','Evidence-SHA256SUMS'],cwd=clean,check=True)
    need(roots['B']['partition_sha256']=='eef45980d5168d2cc976de6a1c9d066f04a89c4bb677dfff5d66b9dfcc8e5b67','stock B')
    hashes={}
    chain=json.loads(subprocess.check_output(['qemu-img','info','--backing-chain','--output=json',start]))
    need([r['filename'] for r in chain]==[str(start.parent/(n+'.qcow2')) for n in ('first-update-B','first-update','installed')],'clean parents')
    for row in chain:
        p=Path(row['filename'])
        need(not p.is_symlink() and not p.stat().st_mode&0o222,'frozen')
        subprocess.run(['qemu-img','check','-q',p],check=True)
        hashes[str(p)]=sha(p)
    frozen(pack,pin)
    need(sha(exe)==exe_pin and exe.stat().st_size==1659704,'7-Zip 26.06')
    need(proof['manifest_sha256']=='03c381ec08570f64bfa1b1a9838b0f7b09e97acd27ec539e2b367bd37d0f7b40','signed manifest')
    bundle=media/'managed-alpha.raucb'
    frozen(bundle,proof['bundle_sha256'])
    api=runpy.run_path(str(scripts/'f8-kit.py'))
    trust=api['trust']()
    cms=prior/'public-signatures/arm64-update.cms'
    manifest=prior/'Offline-Signing/arm64-update-manifest.raucm'
    with bundle.open('rb') as stream:
        stream.seek(-8,2)
        size=int.from_bytes(stream.read(8),'big')
        need(0<size<=65536,'footer size')
        stream.seek(-8-size,2)
        need(stream.read(size)==cms.read_bytes(),'embedded CMS')
    decoded=subprocess.check_output([api['ssl'],'cms','-verify','-binary','-inform','DER','-purpose','any','-x509_strict','-nointern','-no-CApath','-no-CAstore','-CAfile',trust/'ca.pem','-certfile',trust/'leaf.pem','-in',cms])
    need(sha(cms)==proof['cms_sha256'] and decoded==manifest.read_bytes() and sha(manifest)==proof['manifest_sha256']==api['expected'],'signed manifest')
    need(b'version=1.3.17' in decoded.splitlines() and ('sha256='+roots['A']['prefix_sha256']).encode() in decoded.splitlines(),'target root')
    return dict(ancestry=hashes,pack=pin,exe=exe_pin,bundle=proof,roots=roots)
if __name__=='__main__':
    for d in (disks,logs):d.mkdir(parents=True)
    save(logs/'source.json',verify())
    print('Clean source, signed update and both installers checked')
