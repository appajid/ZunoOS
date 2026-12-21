"""Generate a single-purpose F16 public packet without touching offline custody."""
from pathlib import Path
import hashlib,json,os,subprocess,sys,shutil,tempfile
os.umask(0o077)
scripts=Path(__file__).resolve().parent
reports=Path('/Volumes/Macintosh HD2/ZunoOS/build/f16-r1')
bulk=Path('/Volumes/Seagate/ZunoOS-f16-r1')
ssl='/opt/homebrew/opt/openssl@3/bin/openssl'
expected='d1074abb337b82bde7a74fb4144ad6121ed6cc50d757a42b8decf7118d9089f3'
leaf='acfd7c9e0f39b9b307fe369d6e74d632b7846cdb00816e1d74fb1eb3283c758a'
enrollment='189ee654bab36148aa6c57502290cc6ce54235b9250d795d1ad2dd3be06b76f5'
def need(ok,why):
    if not ok:raise ValueError(why)
def sha(b):return hashlib.sha256(b).hexdigest()
def filehash(path):
    with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def trust():
    public=reports.parent/'a33-managed-alpha-r1/public/update'
    need(sha(subprocess.check_output([ssl,'x509','-in',public/'leaf.pem','-outform','DER']))==leaf,'enrolled update leaf')
    subprocess.run([ssl,'verify','-x509_strict','-check_ss_sig','-crl_check','-trusted',public/'ca.pem','-CRLfile',public/'crl.pem',public/'leaf.pem'],check=True)
    return public
def kit():
    trust()
    folder=reports/'build-1'
    audit=json.loads((folder/'audit-1/verified.json').read_bytes())
    manifest=(folder/'update-manifest.raucm').read_bytes()
    need(audit['manifest']==sha(manifest)==expected and audit['version']=='1.3.18' and audit['arch']=='arm64','reviewed update')
    need(audit['B']['prefix_sha256']=='c5cc17d454c784c6eb72e23eda2b1dd8cdcfb23feff894434f69b1fccb47128d','root identity')
    need(audit['construction']=='35a17c7e1f7fb3a367470d9047d0e9678e6f6f782824333f50d157d15d97f329','construction')
    need(audit['A']['partition_sha256']=='f6fd2c2eca8871348967a9ab9035852bc2b6d29cd54a2b8f1c13258f92b115e2','F15 base')
    old=reports.parent/'android-installer-1316-r1/Offline-Signing'
    enroll=(old/'enrollment.txt').read_bytes()
    need(sha(enroll)==enrollment,'enrollment pin')
    name='arm64-update-manifest.raucm'
    purpose='managed-alpha-qemu-f16-arm64-update'
    request=dict(channel='managed-alpha',purpose=purpose,scope='F16 ARM64 QEMU only, 1.3.18 update from F15 preview, no rescue or release index',
                 enrollment_manifest_sha256=enrollment,leaf_der_sha256={'update':leaf},inputs={name:expected})
    payload=(json.dumps(request,indent=2)+'\n').encode()
    pin=sha(payload)
    original=scripts/'sign-managed-alpha-offline.py'
    need(filehash(original)=='a71e91b67f422f6a392e93026142ba9e4a85e5a3ec430ec6e7b4d60cc579756c','offline signer base')
    text=original.read_text()
    text=text[:text.index('ARCHES =')] + text[text.index('def ssl('):]
    text=text[:text.index('    update_purposes=')]+f"""    if sha(request_bytes) != '{pin}' or request['purpose'] != '{purpose}':
        parser.error('Only the reviewed F16 request is allowed')
    roles = ('update',)
    items = [('arm64','update','{name}','arm64-update.cms')]
"""+text[text.index('    if not args.custody.is_dir()'):]
    text=text[:text.index("        if role == 'update':")]+"""        if b'version=1.3.18' not in data.splitlines() or b'compatible=zunoos-managed-alpha-arm64-update' not in data.splitlines():
            parser.error('ARM64 update required')
"""+text[text.index('        reviewed[input_name]'):]
    script=(old/'sign-offline.sh').read_text()
    need(sha(script.encode())=='20336d866e93775046f87ced6b5ab820f605b7c724483167ed18ba3c238c34c5','launcher checksum')
    script=script.replace('fcec7b96b113863eb5da05b8a99dd4a7322756d853ca95c3197958485122e101',pin)
    need(pin in script,'launcher pin')
    target=reports/'Offline-Signing'
    need(not target.exists(),'new kit')
    with tempfile.TemporaryDirectory(dir=reports) as tmp:
        d=Path(tmp)/'kit'
        d.mkdir()
        files={name:manifest,'signing-request.json':payload,'enrollment.txt':enroll,'sign-managed-alpha-offline.py':text.encode(),'sign-offline.sh':script.encode()}
        for k,v in files.items():(d/k).write_bytes(v)
        (d/'SHA256SUMS').write_text(''.join(f'{sha(v)}  {k}\n' for k,v in sorted(files.items())))
        subprocess.run(['sh','-n',d/'sign-offline.sh'],check=True)
        subprocess.run([sys.executable,'-IB',d/'sign-managed-alpha-offline.py','--help'],check=True,stdout=subprocess.DEVNULL)
        subprocess.run(['shasum','-a','256','-c','SHA256SUMS'],cwd=d,check=True)
        d.rename(target)
    print('request',pin,'checksums',filehash(target/'SHA256SUMS'),flush=True)
if __name__=='__main__':
    need(bulk.parent.is_mount() and reports.parents[2].is_mount(),'volumes')
    kit()
