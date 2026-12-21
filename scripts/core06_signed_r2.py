"""Authenticate the frozen R2 inputs for each serialized clean-install stage."""
from core06_files import *
from core06_r2 import *
ipin='348265296fc1ba2c76ddac11f69853887cee45dd4b62562b2582ad72d3a3499c'
cpin='3f7997d3d3b15888c387ffb5ed49e99a472551eab99d4e1b68eda2661b9d111f'
package=r2
cms=other/'Rescue-1.3.19-R2/release-index.cms'
need(arch in arches and cms.resolve()==cms and package.resolve()==package and not os.path.lexists(work),'clean isolated target')
proof=result('cms')
need(proof['accepted'] and proof['altered_refused'] and proof['arch']==arch and
     proof['release_index']==ipin and proof['cms']==cpin and proof['enrollment']==enrollment,'signed R2 guest check')
blob=verify['read_small'](package/'release-index.json',verify['MAX_INDEX'])
sig=verify['read_small'](cms,65536)
need(digest(blob)==ipin and digest(sig)==cpin,'R2 index and CMS')
verify['check_index_bytes'](openssl,blob,sig,trust,enrollment)
doc=json.loads(blob,object_pairs_hook=verify['parse_object'])
need((doc['candidate'],doc['version'],doc['channel'],doc['track'],doc['enrollment_sha256'])==
     (rid,'1.3.19','managed-alpha','qemu-alpha',enrollment),'signed identity')
assets={e['path']:e['sha256'] for e in doc['artifacts']}
invpath='inventory/source-inventory.json'
need(len(assets)==len(doc['artifacts'])==8 and set(verify['MEDIA'])<=assets.keys() and
     sha(package/invpath)==doc['source_inventory_sha256']==assets[invpath],'signed inventory')
inv=read(package/invpath)
need(inv['installer_version']=='1.3.10' and inv['update_version']=='1.3.19','versions')
record=inv['architectures'][arch]
res=record['rescue']
bundle=update(arch)
img=media(arch)
manifest=record['update']['manifest_sha256']
need(assets[img]==res['sealed_installer_sha256']==result('make')['sha256'] and
     assets[bundle]==record['update']['bundle_sha256'],'indexed media')
def asset(key):
    path=package/key
    before=stamp(path)
    need(path.resolve()==path and not path.stat().st_mode & 0o222 and sha(path)==assets[key] and stamp(path)==before,key)
    return before
def previous_run(stage,filename):
    job=good('slotrb'+stage,arch)
    value=read(job/'verified.json')
    parent=scratch/job.name/arch/(filename+'.qcow2')
    need(value['arch']==arch and value['index']==ipin and value['cms']==cpin and value['rescue']==assets[img]
         and parent.resolve()==parent and not parent.stat().st_mode&0o222 and stamp(parent)==value['disk'],'signed parent')
    return job,value,parent
def finish(**kwargs):
    need(sha(cms)==cpin and sha(package/'release-index.json')==ipin,'unchanged index')
    write(out/'verified.json',dict(arch=arch,index=ipin,cms=cpin,rescue=assets[img],physical_arm64='pending',**kwargs))
