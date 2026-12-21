"""Provenance for private R5 images. Only the R4 rescue filesystem changes."""
from core06_r4_index import *
need(task.startswith('slotr5') and not os.path.lexists(work),'exclusive R5 run')
sig,cpin=authenticate_r4()
need(cpin=='cbc28028c9aeb532e7dc3773ea8d6a9ff5c32749289355aae914380fc6a62e16','R4 CMS')
prior_doc=json.loads(blob,object_pairs_hook=verify['parse_object'])
inputs4={row['path']:row['sha256'] for row in prior_doc['artifacts']}
source_inventory=r4/'inventory/source-inventory.json'
need(len(inputs4)==8 and prior_doc['candidate']==cid and
    sha(source_inventory)==inputs4['inventory/source-inventory.json']==prior_doc['source_inventory_sha256'],'R4 inventory')
parent=read(source_inventory)
records=parent['architectures']
cid5='managed-alpha-1-3-19-qemu-r5'
r5=sea/'ZunoOS-managed-alpha-1.3.19-qemu-r5'
home5=other/'Rescue-1.3.19-R5'
need(home5.resolve()==home5 and r5.resolve()==r5,'canonical paths')
review5=good('slotr4uuidreview','both')
review_id='0176228b5326471affec33d1271879bf12911be9519ded5c0f1f8413cfd615ca'
need(sha(review5/'audit.json')==review_id==read(review5/'verified.json')['audit'],'review hash')
audit5=read(review5/'audit.json')
compiler=good('slotr4uuidcompile','both')
build5=read(compiler/'verified.json')
need(audit5['variant'] and audit5['index']==build5['index']==ipin and audit5['cms']==build5['cms']==cpin
    and compiler.name in audit5['stages'] and all(sha(scripts.parent/'installer'/n)==h for n,h in build5['sources'].items()),'verified source')
def binary(cpu):
    proof=audit5['tests'][cpu]
    tool=build5['tools'][cpu]
    p=scratch/('build-'+compiler.name)/'bin'/cpu/'zuno-install'
    need(proof==read(good('slotr4uuidtest',cpu)/'verified.json') and proof['cycles']==32 and proof['fresh']
        and proof['build']==compiler.name and proof['rescue']==inputs4[media(cpu)] and tool['tests']==17
        and p.resolve()==p and sha(p)==tool['hash']==proof['binary'] and p.stat().st_size==tool['bytes'],'tested installer only')
    return p
def finish5(**kw):
    need(authenticate_r4()==(sig,cpin) and frozen_r4()==(frozen,pins),'unchanged R4')
    write(out/'verified.json',dict(arch=arch,candidate=cid5,parent_index=ipin,parent_cms=cpin,
        review=review_id,physical_arm64='pending',release=False,cms='pending',**kw))
def job5(step,cpu):
    path=good('slotr5'+step,cpu)
    v=read(path/'verified.json')
    need(v['candidate']==cid5 and v['arch']==cpu and v['parent_index']==ipin and v['parent_cms']==cpin
         and v['review']==review_id and not v['release'] and v['physical_arm64']=='pending' and v['cms']=='pending','R5 receipt')
    return path,v
def frozen5():
    d,v=job5('freeze','both')
    need(sha(r5/'release-index.json')==v['index'] and sha(r5/'SHA256SUMS')==v['checksums'],'R5 index')
    names={str(f.relative_to(r5)) for f in r5.rglob('*') if f.is_symlink() or not f.is_dir()}
    need(names==set(v['stamps']) and len(names)==10 and all(stable(r5/n)==s for n,s in v['stamps'].items()),'R5 inventory')
    return d,v
