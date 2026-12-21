"""R3 is a known-good control only. Never accept its CMS for R4."""
from core06_r4_index import *
need(arch=='both','shared control')
subprocess.run(['/usr/bin/shasum','-a','256','-c','SHA256SUMS'],cwd=signkit,check=True)
need(sha(packet/'evidence.sha256')==receipt['evidence'],'evidence manifest')
for line in (packet/'evidence.sha256').read_text().splitlines():
    h,n=line.split('  ',1)
    path=Path(n)
    if path.name in ('roadmap_progress.py','f18_queue.py'):
        path=handoff/'pre-signing-scripts'/path.name
    need(path.stat().st_size<2000000 and sha(path)==h,'kit evidence '+n)
current,measured=authenticate_r4()
print('R4 CMS verified',measured,flush=True)
cmd=[openssl,'cms','-verify','-binary','-inform','DER','-x509_strict','-purpose','any','-nointern','-no-CApath','-no-CAstore',
     '-CAfile',trust/'bootstrap/ca.pem','-certfile',trust/'bootstrap/leaf.pem','-content']
for label,path,expected in [('R3',r3/'release-index.json',old_index),('R4',index_path,ipin)]:
    need(sha(path)==expected and digest(old_sig)==old_cms,'control inputs')
    proc=subprocess.run(cmd+[path],input=old_sig,capture_output=True)
    write(out/(label+'.log'),proc.stderr.decode(errors='replace'))
    if label=='R3':
        need(proc.returncode==0 and digest(proc.stdout)==old_index,'positive control')
    else:
        need(proc.returncode!=0 and b'CMS_verify:content verify error' in proc.stderr,'content refusal')
write(out/'verified.json',dict(arch=arch,candidate=cid,index=ipin,cms=measured,accepted=True,prior_cms=old_cms,prior_index=old_index,kit=kpin,
    original_accepted=True,old_signature_refused=True,physical_arm64='pending',release=False,
    reason='CMS_verify:content verify error',scope='Host R4 verification and R3 control'))
print('R3 CMS verified on R3 and refused for R4')
