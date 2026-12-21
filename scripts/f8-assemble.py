"""Accept one public signature from offline custody, then assemble the F8 test bundle."""
import json,os,runpy,subprocess,shutil,tempfile
from pathlib import Path
os.umask(0o077)
api=runpy.run_path(str(Path(__file__).with_name('f8-kit.py')))
reports,bulk,ssl,sha,need,filehash,expected=[api[k] for k in ('reports','bulk','ssl','sha','need','filehash','expected')]
need(reports.parents[2].is_mount() and bulk.parent.is_mount(),'volumes')
kit=reports/'Offline-Signing'
need(filehash(kit/'SHA256SUMS')=='39250659221f7d13d192c755c6c1defabc4b0187c5fbc82ed729c00c24b3b28c','kit')
subprocess.run(['shasum','-a','256','-c','SHA256SUMS'],cwd=kit,check=True)
request=filehash(kit/'signing-request.json')
need(request=='e88ca094ccdfff37a50cfe252d8b99597cd7bb2b1b5532df32c4c39765ffd7aa','request')
doc=(kit/'arm64-update-manifest.raucm').read_bytes()
need(sha(doc)==expected,'manifest')
trust=api['trust']()
folder=reports/'public-signatures'
need(not folder.is_symlink() and folder.is_dir() and [x.name for x in folder.glob('*.cms')]==['arm64-update.cms'],'one public arm64-update.cms required')
path=folder/'arm64-update.cms'
need(path.is_file() and not path.is_symlink() and 0<path.stat().st_size<=65536,'CMS size or type')
cms=path.read_bytes()
decoded=subprocess.run([ssl,'cms','-verify','-binary','-inform','DER','-purpose','any','-x509_strict','-nointern','-no-CApath','-no-CAstore','-CAfile',trust/'ca.pem','-certfile',trust/'leaf.pem'],input=cms,capture_output=True,check=True).stdout
need(decoded==doc,'CMS must authenticate this exact manifest')
src=bulk/'build-1/artifacts/construction.raucb'
need(filehash(src)=='3762abd3c5b92534c777cfb8ffb180b51f565a7b7881c309bbf17444addaadab' and not src.stat().st_mode&0o222,'reviewed construction')
target=bulk/'media'
record=reports/'signed-bundle-verification.json'
need(not target.exists() and not record.exists(),'fresh output required')
with tempfile.TemporaryDirectory(dir=bulk) as tmp:
    d=Path(tmp)/'media'
    d.mkdir()
    bundle=d/'managed-alpha.raucb'
    with src.open('rb') as f,bundle.open('xb') as out:
        end=f.seek(-8,2)
        n=int.from_bytes(f.read(8),'big')
        need(0<n<=65536 and (end-n)%4096==0,'envelope')
        left=end-n
        f.seek(0)
        while left:
            block=f.read(min(1048576,left))
            need(block,'premature EOF')
            out.write(block)
            left-=len(block)
        out.write(cms)
        out.write(len(cms).to_bytes(8,'big'))
        out.flush()
        os.fsync(out.fileno())
    bundle.chmod(0o400)
    with bundle.open('rb') as f:
        f.seek(end-n)
        need(f.read()==cms+len(cms).to_bytes(8,'big'),'CMS readback')
    proof=dict(request_sha256=request,cms_sha256=sha(cms),manifest_sha256=expected,bundle_sha256=filehash(bundle),bundle_bytes=bundle.stat().st_size)
    d.rename(target)
    with record.open('x') as f:json.dump(proof,f,indent=2)
    print(proof)
