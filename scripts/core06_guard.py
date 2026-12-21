"""Read-only pin selection for disposable R3 boot-policy trials."""
from core06_files import *
from core06_r3_index import *
import base64
need(task.startswith(('slotr3guard','slotr4','slotr5')) and not work.exists(),'new trial')
sig,cpin=authenticate_r3()
doc=json.loads(blob,object_pairs_hook=verify['parse_object'])
inv=r3/'inventory/source-inventory.json'
reviewed=good('slotr3accept','both')
reviewed_audit=reviewed/'audit.json'
need(sha(reviewed_audit)=='07792386a441a64c0af762ebc4fed50d0361cc5e6d82ef9a6a14b55de4e37835','prior review')
baseline=read(reviewed_audit)
need(doc['candidate']==cid and doc['track']=='qemu-alpha' and doc['version']=='1.3.19' and
     doc['enrollment_sha256']==enrollment and baseline['index']==ipin and baseline['cms']==cpin and
     sha(inv)==doc['source_inventory_sha256']==baseline['assets']['inventory/source-inventory.json'],'signed reference')
policy=scripts.parent/'config/installer/verify-squashfs-root'
def reference(cpu):
    ref=read(inv)['architectures'][cpu]
    prev=good('slotr3liveretry',cpu)
    v=read(prev/'verified.json')
    parent=scratch/prev.name/cpu/'ordinary-2.qcow2'
    z=read(good('slotr3rootcheck',cpu)/'verified.json')
    a=ref['rescue']['slot_a_partition_sha256']
    b=ref['root_sha256']
    size=ref['root_bytes']
    need(v==baseline['checks'][cpu]['retry'] and v['disk']==stable(parent) and v['roots']==z['roots'] and
         v['roots']['A']['partition_sha256']==a and v['roots']['B']['prefix_sha256']==b
         and 0<size<=2**30 and z['initrd']['A']==z['initrd']['B'],'accepted parent')
    return parent,dict(A=a,B=b,size=size,initrd=z['initrd']['A'])
def overlay(parent,dest):
    stable(parent)
    need(dest.parent.resolve()==dest.parent and not os.path.lexists(dest) and dest.is_relative_to(work),'child only')
    subprocess.run(['qemu-img','create','-q','-f','qcow2','-F','qcow2','-b',parent,dest],check=True)
    return dest
def inputs(stage,cpu):
    job=good('slotr3guard'+stage,cpu)
    v=read(job/'verified.json')
    need(v['source_index']==ipin and v['source_cms']==cpin and v['arch']==cpu and v['variant']
         and v['policy']==sha(policy) and v['reference']==reference(cpu)[1] and not v['release'],'prior stage')
    return job,v
def tested_base():
    job,v=inputs('build',arch)
    p=scratch/job.name/arch/'guard.qcow2'
    need(stable(p)==v['disk'],'unchanged test base')
    lineage(p,source)
    return p
def done(**kw):
    need(frozen_r3()==(frozen,pins) and authenticate_r3()==(sig,cpin),'unchanged signed input')
    if arch in arches:
        need(reference(arch)==(source,ref),'unchanged seed')
        kw.update(reference=ref,parent=str(source))
    write(out/'verified.json',dict(arch=arch,source_index=ipin,source_cms=cpin,candidate=cid,
          policy=sha(policy),variant=True,release=False,physical_arm64='pending',**kw))
if arch in arches:
    source,ref=reference(arch)
    folder=work/arch
    if not task.startswith(('slotr5', 'slotr4uuid', 'slotr4live', 'slotr4seal-', 'slotr4clean-', 'slotr4picker-', 'slotr4revert-', 'slotr4integrity-', 'slotr4back-', 'slotr4retry-')):
        folder.mkdir(parents=True)
        (out/arch).mkdir()
