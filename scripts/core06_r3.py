"""R3 reuses the qualified worker-only starting roots. No private signing inputs."""
from core06_r2 import *

ip='348265296fc1ba2c76ddac11f69853887cee45dd4b62562b2582ad72d3a3499c'
cp='3f7997d3d3b15888c387ffb5ed49e99a472551eab99d4e1b68eda2661b9d111f'
public=other/'Rescue-1.3.19-R2/release-index.cms'
review=good('slotmemreview','both')
review_hash='f4827851667b568a3a3fec8869830c317d66690b2d6b720dcf0e6b9484918139'
index=(r2/'release-index.json').read_bytes()
signature=public.read_bytes()
need(digest(index)==ip and digest(signature)==cp and sha(trust/'enrollment.txt')==enrollment,'R2 anchor')
verify['check_index_bytes'](openssl,index,signature,trust,enrollment)
doc=json.loads(index,object_pairs_hook=verify['parse_object'])
need(doc['candidate']==rid and doc['enrollment_sha256']==enrollment,'parent identity')
assets={v['path']:v['sha256'] for v in doc['artifacts']}
inventory=r2/'inventory/source-inventory.json'
need(len(assets)==8 and sha(inventory)==assets['inventory/source-inventory.json']==doc['source_inventory_sha256'],'inventory')
refs=read(inventory)['architectures']
need(sha(review/'review.json')==review_hash,'memory review')
runs=read(review/'review.json')['tests']
def finish(**kw):
    write(out/'verified.json',dict(index=ip,cms=cp,review=review_hash,arch=arch,
          candidate='1.3.19 R3',release=False,physical_arm64='pending',**kw))
def prior_job(stage,cpu):
    job=good('slotr3'+stage,cpu)
    proof=read(job/'verified.json')
    need(proof['index']==ip and proof['cms']==cp and proof['review']==review_hash and
         proof['arch']==cpu and not proof['release'],'stage anchor')
    return job,proof
def stable(path):
    need(path.resolve()==path and path.is_file() and not path.stat().st_mode&0o222,'immutable '+str(path))
    return stamp(path)
def root_for(cpu):
    v=runs[cpu]
    job=good('slotmemfix',cpu)
    proof=read(job/'verified.json')
    root=scratch/job.name/'artifacts/trial.squashfs'
    need(v['test']==job.name and proof==v['receipt'] and str(root)==v['variant_root'] and
         proof['arch']==cpu and proof['index']==ip and proof['cms']==cp and proof['variant'] and
         proof['monitor']['updater']==proof['tool']['hash'] and proof['monitor']['limits']==['33554432','67108864']
         and proof['rescue']==assets[media(cpu)] and proof['bundle']==assets[update(cpu)] and
         proof['A']['partition_sha256']==proof['cut']['recovered_A']['partition_sha256'] and
         proof['picker']=='confirmed B after retry' and v['variant']['max_events']==0,'qualified A')
    return root,proof
