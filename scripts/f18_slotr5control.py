"""R4 is a known-good control only. Never accept its CMS for R5."""
from core06_r5_index import *
need(arch=='both','shared control')
subprocess.run(['/usr/bin/shasum','-a','256','-c','SHA256SUMS'],cwd=signkit,check=True)
need(sha(packet/'evidence.sha256')==receipt['evidence'],'evidence manifest')
for line in (packet/'evidence.sha256').read_text().splitlines():
    h,n=line.split('  ',1)
    path=Path(n)
    if path.name in ('roadmap_progress.py','f18_queue.py'):
        path=handoff/'pre-signing-scripts'/path.name
    need(path.stat().st_size<2000000 and sha(path)==h,'kit evidence '+n)
cmd=[openssl,'cms','-verify','-binary','-inform','DER','-x509_strict','-purpose','any','-nointern','-no-CApath','-no-CAstore',
     '-CAfile',trust/'bootstrap/ca.pem','-certfile',trust/'bootstrap/leaf.pem','-content']
for label,path,expected in [('R4',r4/'release-index.json',old_index),('R5',index_path,ipin)]:
    need(sha(path)==expected and digest(old_sig)==old_cms,'control inputs')
    proc=subprocess.run(cmd+[path],input=old_sig,capture_output=True)
    write(out/(label+'.log'),proc.stderr.decode(errors='replace'))
    if label=='R4':
        need(proc.returncode==0 and digest(proc.stdout)==old_index,'positive control')
    else:
        need(proc.returncode!=0 and b'CMS_verify:content verify error' in proc.stderr,'content refusal')
need(frozen5()==(frozen,pins) and authenticate_r4()==(old_sig,old_cms),'stable inputs')
write(out/'control.json',dict(scope='R4 signature control only. No R5 signature verified by this job.',prior_cms=old_cms,prior_index=old_index,index=ipin,
    r4_on_r4='accepted',r4_on_r5='refused',reason='CMS_verify:content verify error',r5_cms_visible=sigpath.is_file(),
    logs={k:sha(out/k) for k in ['R4.log','R5.log']},physical_arm64='pending',release=False))
print('R4 accepted on R4 and refused on R5. R5 signature visible:',sigpath.is_file())
