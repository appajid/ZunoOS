"""Authenticate detached, architecture-specific R4 rescue signatures. No private key access."""
from core06_r4 import *
request_id='581c27911e1205b4a4c5262441b880102a77ce7bc89333b37f3ed1459b8dfc6c'
checks_id='349e487648ab7aef447ab837815d214aa15b2afafce04f62777e27b87f17a621'
kit_job=good('slotr4kit','both')
kit_proof=read(kit_job/'verified.json')
need(kit_proof['source_index']==ipin and kit_proof['source_cms']==cpin and kit_proof['review']==audit4
     and kit_proof['candidate']=='1.3.19 R4' and kit_proof['signatures_pending'],'handoff identity')
def signed_job(phase,cpu):
    path=good('slotr4'+phase,cpu)
    v=read(path/'verified.json')
    need(v['request']==request_id and v['candidate']=='1.3.19 R4' and v['arch']==cpu and v['kit']==checks_id
         and v['source_index']==ipin and v['source_cms']==cpin and v['policy']==sha(policy)
         and not v['release'] and v['physical_arm64']=='pending','signed stage')
    return path,v
def signed_receipt(**kw):
    need(frozen_r3()==(frozen,pins) and authenticate_r3()==(sig,cpin),'R3 anchors')
    write(out/'verified.json',dict(arch=arch,request=request_id,kit=checks_id,candidate='1.3.19 R4',
        source_index=ipin,source_cms=cpin,policy=sha(policy),release=False,physical_arm64='pending',**kw))
kit=other/'Rescue-1.3.19-R4/Offline-Signing'
exports=kit.parent/'public-signatures'
need(kit.resolve()==kit and kit_proof['kit']==str(kit) and sha(kit/'signing-request.json')==kit_proof['request']==request_id and
     sha(kit/'SHA256SUMS')==kit_proof['checksums']==checks_id and sha(kit_job/'audit.json')==kit_proof['audit'],'reviewed kit')
req=read(kit/'signing-request.json')
need(req['enrollment_manifest_sha256']==enrollment and req['channel']=='managed-alpha'
     and req['purpose']=='managed-alpha-qemu-1.3.10-rescue' and set(req['leaf_der_sha256'])=={'rescue'}
     and set(req['inputs'])=={c+'-rescue-template-pin.txt' for c in arches},'rescue request')
need(exports.resolve()==exports and {f.name for f in exports.iterdir() if not f.name.startswith('.')}=={c+'-rescue.cms' for c in arches},'exports')
def docs(cpu):
    return kit/(cpu+'-rescue-template-pin.txt'),exports/(cpu+'-rescue.cms')
def pair():
    leaf=trust/'rescue/leaf.pem'
    cert=['-no-CAstore','-no-CApath','-CAfile',trust/'rescue/ca.pem']
    fp=digest(subprocess.check_output([openssl,'x509','-in',leaf,'-outform','DER']))
    need(fp==req['leaf_der_sha256']['rescue'],'enrolled rescue leaf')
    subprocess.run([openssl,'verify','-crl_check','-x509_strict',*cert,'-CRLfile',trust/'rescue/crl.pem',leaf],check=True)
    accepted={}
    for cpu in arches:
        job,b=r4_job('make',cpu)
        boot,t=r4_job('boot',cpu)
        pin,sig=docs(cpu)
        need(t['build']==job.name and t['old_refused'] and t['installer']==b['media']['sha256']
             and fp==refs[cpu]['rescue']['rescue_leaf_der_sha256'] and
             all(f.is_file() and f.resolve()==f and 0<f.stat().st_size<65536 for f in (pin,sig)),'bound inputs')
        data=pin.read_bytes()
        need(data==f"ZUNO_RESCUE_PIN_V1\n{cpu} {b['template']}\n".encode() and
             digest(data)==req['inputs'][pin.name]==b['pin']==t['pin']==kit_proof['architectures'][cpu]['pin'],'reviewed pin')
        blob=sig.read_bytes()
        need(subprocess.check_output([openssl,'cms','-cmsout','-inform','DER','-outform','DER'],input=blob)==blob,'canonical DER')
        def verify_pin(content):
            with tempfile.TemporaryDirectory(dir=scratch) as tmp:
                f=Path(tmp)/'pin.txt'
                f.write_bytes(content)
                return subprocess.run([openssl,'cms','-verify','-binary','-inform','DER','-content',f,
                        '-nointern','-certfile',leaf,*cert,'-purpose','any'],input=blob,capture_output=True)
        ok=verify_pin(data)
        need(ok.returncode==0 and ok.stdout==data,'signature '+cpu)
        other_cpu=next(c for c in arches if c!=cpu)
        for bad in (docs(other_cpu)[0].read_bytes(),data[:-2]+(b'1' if data[-2:-1]==b'0' else b'0')+b'\n'):
            refused=verify_pin(bad)
            need(refused.returncode!=0 and b'content verify error' in refused.stderr,'negative control')
        accepted[cpu]=dict(signature=digest(blob),pin=digest(data),template=b['template'],leaf=fp,altered_refused=True,cross_refused=True)
        print(cpu,'verified and refused swapped and altered pins',digest(blob))
    need(len({v['signature'] for v in accepted.values()})==2,'distinct signatures')
    return accepted
def auth():
    a=signed_job('auth','both')[1]
    need(a['request']==request_id and all(sha(docs(cpu)[1])==a['pair'][cpu]['signature']
        and sha(docs(cpu)[0])==a['pair'][cpu]['pin'] for cpu in arches),'same signatures')
    return a['pair']
