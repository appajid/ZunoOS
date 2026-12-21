"""Rehearse from the CMS-authenticated R3 package in a separate disk chain."""
from core06_files import *
from core06_r3_index import *

need(arch in arches and task.startswith('slotr3live') and not os.path.lexists(work),'new guest target')
need(shutil.disk_usage(sea).free>32*2**30,'Seagate capacity')
sig,cpin=authenticate_r3()
audit=good('slotr3cmsaudit','both')
v=read(audit/'verified.json')
guest=good('slotr3cms',arch)
g=read(guest/'verified.json')
need(cpin=='8f2e829de22f41d2dc2a550601b27100d07945d9eb51e312bea8356ee50f9c1d'==v['cms']==g['cms']
     and v['coverage']==8 and v['jobs'][arch]==guest.name and v['index']==g['index']==ipin and
     g['accepted'] and g['altered_refused'] and g['enrollment']==enrollment and
     sha(guest/(arch+'.serial.log'))==g['serial_sha256'],'verified R3 CMS')
doc=json.loads(blob,object_pairs_hook=verify['parse_object'])
need((doc['candidate'],doc['channel'],doc['version'],doc['enrollment_sha256'],doc['track'])==
     (cid,'managed-alpha','1.3.19',enrollment,'qemu-alpha'),'signed identity')
package=r3
assets={e['path']:e['sha256'] for e in doc['artifacts']}
inv='inventory/source-inventory.json'
need(len(assets)==len(doc['artifacts'])==8 and set(verify['MEDIA'])<=assets.keys() and
     sha(package/inv)==assets[inv]==doc['source_inventory_sha256'],'signed inventory')
data=read(package/inv)
record=data['architectures'][arch]
res=record['rescue']
signer=auth()[arch]
img,bundle=media(arch),update(arch)
manifest=record['update']['manifest_sha256']
meta={'partition':res['slot_a_partition_sha256']}
need(data['installer_version']=='1.3.10' and data['update_version']=='1.3.19'
     and data['rescue_signing_request_sha256']==request_id and res['cms_sha256']==signer['signature']
     and res['signed_pin_sha256']==signer['pin'] and res['template_sha256']==signer['template']
     and res['sealed_installer_sha256']==assets[img] and record['update']['bundle_sha256']==assets[bundle],'media binding')
print('Authenticated R3 release index and inventory',arch,ipin,cpin)
def asset(key):
    path=package/key
    before=stable(path)
    need(before==pins['stamps'][key] and sha(path)==assets[key] and stable(path)==before,'R3 asset '+key)
    return before
def previous_run(stage,filename):
    job=good('slotr3live'+stage,arch)
    v=read(job/'verified.json')
    disk=scratch/job.name/arch/(filename+'.qcow2')
    need(v['index']==ipin and v['cms']==cpin and v['arch']==arch and v['candidate']==cid and
         v['rescue']==assets[img] and stable(disk)==v['disk'],'R3 signed parent')
    return job,v,disk
def finish(**kwargs):
    need(frozen_r3()==(frozen,pins) and authenticate_r3()==(sig,cpin),'unchanged R3 sources')
    logs={}
    for f in out.rglob('*.log'):
        if f.name=='console.log':continue
        need(not re.search('Memory cgroup out of memory|Killed process|oom-kill|SQUASHFS error|Kernel panic|worker query timed out|File system check failed|ZUNO_RESCUE_FS REFUSED|EXT4-fs error|I/O error|Oops:',f.read_text(errors='replace')),'fault '+str(f))
        logs[str(f.relative_to(out))]=sha(f)
    need(logs,'guest records')
    write(out/'verified.json',dict(arch=arch,index=ipin,cms=cpin,candidate=cid,release=False,physical_arm64='pending',
          rescue=assets[img],signature=signer['signature'],update_sha256=assets[bundle],transcripts=logs,**kwargs))
