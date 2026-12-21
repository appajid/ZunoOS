from f18_slotkit import *
request='2af206ed6df31e2c0d5eb2e56ab6f122f52b6824a15b73e782c9431c308260dd'
checksum='c6bb76430d9164dbab8c327b39ce1cddadb53e68cba985802b7af884b1afea45'
name='managed-alpha-update.raucb'
def proofs():
    inputs()
    need(sha(kit/'SHA256SUMS')==checksum and sha(kit/'signing-request.json')==request,'request binding')
    subprocess.run(['shasum','-a','256','-c','SHA256SUMS'],cwd=kit,check=True)
    check_only(kit,request)
    public=base/'a33-managed-alpha-r1/public/update'
    need(digest(subprocess.check_output([openssl,'x509','-in',public/'leaf.pem','-outform','DER']))==leaf,'update leaf')
    subprocess.run([openssl,'verify','-x509_strict','-check_ss_sig','-crl_check','-trusted',public/'ca.pem','-CRLfile',public/'crl.pem',public/'leaf.pem'],check=True)
    cmd=[openssl,'cms','-verify','-binary','-inform','DER','-purpose','any','-x509_strict','-nointern','-no-CApath','-no-CAstore','-CAfile',public/'ca.pem','-certfile',public/'leaf.pem']
    folder=out.parent/'public-signatures'
    need(folder.resolve()==folder and {p.name for p in folder.glob('*.cms')}=={a+'-update.cms' for a in arches},'exports')
    blobs={}
    for cpu in arches:
        p=folder/(cpu+'-update.cms')
        need(p.resolve()==p and p.is_file() and 0<p.stat().st_size<=65536,'CMS')
        cms=p.read_bytes()
        decoded=subprocess.run(cmd,input=cms,capture_output=True,check=True).stdout
        doc=(kit/(cpu+'-update-manifest.raucm')).read_bytes()
        need(decoded==doc and cms.count(doc)==1,'manifest match')
        bad=cms.replace(doc,doc.replace(b'1.3.19',b'1.3.18'))
        need(bad!=cms and subprocess.run(cmd,input=bad,capture_output=True).returncode!=0,'altered version')
        blobs[cpu]=cms
        print(cpu,'pinned signature OK, changed version refused',digest(cms),flush=True)
    return blobs
def combine():
    blobs=proofs()
    record={}
    for cpu,cms in blobs.items():
        build=good('slotbuild',cpu)
        art=scratch/build.name/'artifacts'
        m=read(build/'verified.json')
        need(m['artifacts']==validate(art,cpu) and (art/'update-manifest.raucm').read_bytes()==(kit/(cpu+'-update-manifest.raucm')).read_bytes(),'reviewed payload')
        src=art/'construction.raucb'
        dest=scratch/task/cpu/name
        dest.parent.mkdir(parents=True)
        h=hashlib.sha256()
        with src.open('rb') as f,dest.open('xb') as w:
            end=f.seek(-8,2)
            n=int.from_bytes(f.read(8),'big')
            left=end-n
            need(0<n<=65536 and left>0 and left%4096==0,'footer')
            f.seek(0)
            while left:
                data=f.read(min(left,1048576))
                need(data,'short bundle')
                h.update(data)
                w.write(data)
                left-=len(data)
            tail=cms+len(cms).to_bytes(8,'big')
            w.write(tail)
            h.update(tail)
            w.flush()
            os.fsync(w.fileno())
        dest.chmod(0o400)
        need(sha(dest)==h.hexdigest(),'bundle readback')
        record[cpu]=dict(path=str(dest),bundle_sha256=h.hexdigest(),cms=digest(cms),manifest=m['artifacts']['update-manifest.raucm']['sha256'],
            root=m['A']['prefix_sha256'],size=m['artifacts']['preview.squashfs']['size'],bytes=dest.stat().st_size)
        print(cpu,'signed bundle',h.hexdigest(),flush=True)
    write(out/'verified.json',dict(request=request,leaf=leaf,architectures=record))
if __name__=='__main__':combine()
