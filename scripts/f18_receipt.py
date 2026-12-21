"""Independently check host bytes and reconcile both guest receipts."""
from f18_common import *
import datetime
ipin='3be6bd6d6d6161706b7d3aada46015d3b05ff24f2ff434ada3cd38d6e6c37b18'
cpin='f4504d2d9fd6951d9583c97efe7bc086a89acd4273bf2b23a0975b2fd5338130'
kit=evidence/'Offline-Signing'
index=package/'release-index.json'
sigpath=evidence/'release-index.cms'
blob=verify['read_small'](index,verify['MAX_INDEX'])
sig=verify['read_small'](sigpath,65536)
need(digest(sig)==cpin and digest(blob)==ipin and (kit/index.name).read_bytes()==blob,'returned bytes')
verify['check_index_bytes'](openssl,blob,sig,trust,enrollment)
doc=json.loads(blob,object_pairs_hook=verify['parse_object'])
need(doc['candidate']==candidate and doc['version']=='1.3.16' and doc['enrollment_sha256']==enrollment,'wrong index')
changed=blob+b'\n'
altered=digest(changed)
targets=[]
jobs=[]
seen=set()
for cpu in arches:
    job=completed('signed',cpu)
    rec=read(job/'verified.json')
    serial=read(job/'serial.json')
    need(not jobs or jobs[-1]['end']<=serial['start'],'overlapping jobs')
    need(serial['task']==job.name and serial['status']==0 and serial['samples']>0 and not serial['collisions'],'isolation')
    need(rec['cms']==cpin and rec['arch']==cpu and rec['release_index']==ipin and rec['altered_index']==altered
         and rec['enrollment']==enrollment and rec['accepted'] and rec['altered_refused'],'evidence')
    log=job/(cpu+'.serial.log')
    need(sha(log)==rec['serial_sha256'],'serial changed')
    seen.update(rec['guest_checked'])
    jobs.append(serial)
    targets.append(rec)
need(len(seen)==len(doc['artifacts'])==8 and seen=={x['path'] for x in doc['artifacts']},'guest coverage')
with tempfile.TemporaryDirectory(dir=scratch) as tmp:
    tmp=Path(tmp)
    role=trust/'bootstrap'
    for label,content in [('original',blob),('added-lf',changed)]:
        copy=tmp/(label+'.json')
        copy.write_bytes(content)
        p=subprocess.run([openssl,'cms','-verify','-binary','-inform','DER','-x509_strict','-purpose','any','-nointern',
             '-no-CApath','-no-CAstore','-CAfile',role/'ca.pem','-certfile',role/'leaf.pem','-content',copy],input=sig,capture_output=True)
        if label=='original':need(p.returncode==0 and p.stdout==blob,'host acceptance')
        else:need(p.returncode!=0 and b'CMS_verify:content verify error' in p.stderr,'host refusal reason')
        write(out/(label+'.log'),p.stderr.decode(errors='replace'))
print('Host accepted original and refused the one-byte alteration. Rechecking 8 files in series.')
count=0
for row in doc['artifacts']:
    path=package/row['path']
    need(path.is_relative_to(package) and path.resolve()==path and path.is_file() and
         (row['arch'],row['kind'])==verify['MEDIA'].get(row['path'],('all','support')),'identity')
    before=stamp(path)
    need(path.stat().st_size==row['bytes'] and sha(path)==row['sha256'] and stamp(path)==before,'digest '+row['path'])
    count+=row['bytes']
    print('MATCH',row['path'])
need(sha(index)==ipin and sha(sigpath)==cpin,'final digest')
write(out/'host-verification.json',dict(candidate=candidate,verified_artifacts=len(seen),index_sha256=ipin,
      cms_sha256=cpin,enrollment_sha256=enrollment,altered_sha256=altered,altered_index_refused=True,verified_bytes=count))
write(out/'verification.json',dict(phase='signed',index_sha256=ipin,signature_sha256=cpin,targets=targets,
      physical_arm64='pending',candidate=candidate))
print('PASS',count,'bytes')
