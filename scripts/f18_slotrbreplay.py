"""Check that the previous valid public CMS cannot authenticate the new R2 index."""
from core06_r2 import *
need(arch=='both','shared host control')
parent_info()
receipt=result('kit','both')
index_hash='348265296fc1ba2c76ddac11f69853887cee45dd4b62562b2582ad72d3a3499c'
kit_hash='aaf8c90b4f82af0c465bfaab4c1e142270828cf6bd6e888b0874632d2834fb71'
folder=other/'Rescue-1.3.19-R2'/'Index-Offline-Signing'
need(folder.resolve()==folder and str(folder)==receipt['path'] and sha(folder/'SHA256SUMS')==receipt['kit_manifest']==kit_hash,'kit')
subprocess.run(['/usr/bin/shasum','-a','256','-c','SHA256SUMS'],cwd=folder,check=True)
need(sha(folder/'release-index.json')==sha(r2/'release-index.json')==receipt['index']==result('freeze','both')['index']==index_hash,'frozen request')
need(read(r2/'release-index.json')['candidate']==rid and read(r2/'release-index.json')['enrollment_sha256']==enrollment,'identity')
for cpu in arches:
    proof=result('check',cpu)
    need(proof['index']==index_hash and proof['artifact_readback'] and proof['serial_sha256']==sha(good('slotrbcheck',cpu)/(cpu+'.serial.log')),'guest references')
cmd=[openssl,'cms','-verify','-binary','-inform','DER','-x509_strict','-purpose','any','-nointern','-no-CApath','-no-CAstore',
     '-CAfile',trust/'bootstrap/ca.pem','-certfile',trust/'bootstrap/leaf.pem','-in',other/'release-index.cms','-content']
checks=[]
for label,package,expected in [('R1',release,r1index),('R2',r2,index_hash)]:
    path=package/'release-index.json'
    need(sha(path)==expected and sha(other/'release-index.cms')==r1cms,'unchanged inputs')
    proc=subprocess.run(cmd+[path],capture_output=True)
    if label=='R1':
        need(proc.returncode==0 and digest(proc.stdout)==r1index,'valid positive control')
    else:
        need(proc.returncode!=0 and b'CMS_verify:content verify error' in proc.stderr,'specific content refusal')
    checks.append(dict(index=label,sha256=expected,exit=proc.returncode))
    write(out/(label+'.log'),proc.stderr.decode(errors='replace'))
write(out/'verified.json',dict(scope='Host control only',kit=kit_hash,index=index_hash,prior_cms=r1cms,
    checks=checks,old_signature_refused=True,reason='CMS_verify:content verify error'))
print('PASS host control: old signature accepted only for original R1 index, refused on R2')
