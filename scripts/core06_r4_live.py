"""Rehearse from the CMS-authenticated R4 package in a separate disk chain."""
from core06_files import *
from core06_r4_index import *

need(arch in arches and task.startswith(('slotr4live','slotr4uuidbase-','slotr4uuidtest-')) and not os.path.lexists(work),'new guest target')
need(shutil.disk_usage(sea).free>32*2**30,'Seagate capacity')
sig,cpin=authenticate_r4()
audit=good('slotr4cmsaudit','both')
v=read(audit/'verified.json')
guest=good('slotr4cms',arch)
g=read(guest/'verified.json')
need(cpin=='cbc28028c9aeb532e7dc3773ea8d6a9ff5c32749289355aae914380fc6a62e16'==v['cms']==g['cms']
     and v['coverage']==8 and v['jobs'][arch]==guest.name and v['index']==g['index']==ipin and
     g['accepted'] and g['altered_refused'] and g['enrollment']==enrollment and
     sha(guest/(arch+'.serial.log'))==g['serial_sha256'],'verified R4 CMS')
doc=json.loads(blob,object_pairs_hook=verify['parse_object'])
need((doc['candidate'],doc['channel'],doc['version'],doc['enrollment_sha256'],doc['track'])==
     (cid,'managed-alpha','1.3.19',enrollment,'qemu-alpha'),'signed identity')
package=r4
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
made=r4_job('make',arch)[1]
bootproof=res['boot_integrity']
need(ref['A']==meta['partition'] and ref['B']==record['root_sha256'] and ref['size']==record['root_bytes']
     and made['policy']==sha(policy) and bootproof['verifier_sha256']==made['guard']
     and bootproof['initrd_sha256']==made['initrd'] and bootproof['kernel_sha256']==made['kernel']
     and bootproof['grub_config_sha256']==made['cfg'] and made['reference']==ref,'R4 integrity policy')
print('Authenticated R4 release index and inventory',arch,ipin,cpin)
def asset(key):
    path=package/key
    before=stable(path)
    need(before==pins['stamps'][key] and sha(path)==assets[key] and stable(path)==before,'R4 asset '+key)
    return before
def previous_run(stage,filename):
    job=good('slotr4live'+stage,arch)
    v=read(job/'verified.json')
    disk=scratch/job.name/arch/(filename+'.qcow2')
    need(v['index']==ipin and v['cms']==cpin and v['arch']==arch and v['candidate']==cid and
         v['rescue']==assets[img] and stable(disk)==v['disk'],'R4 signed parent')
    return job,v,disk
def finish(**kwargs):
    need(frozen_r4()==(frozen,pins) and authenticate_r4()==(sig,cpin),'unchanged R4 sources')
    checks={}
    for name,slot in paths[task.split('-')[0]].items():
        log=out/arch/name
        check_boot(log,slot,ref)
        checks[name]=sha(log)
    logs={}
    for f in out.rglob('*.log'):
        if f.name=='console.log':continue
        need(not re.search('Memory cgroup out of memory|Killed process|oom-kill|fsck[.]squashfs|fsck exited|ZUNO_ROOT REFUSED|ZUNO_ROOT BLOCKED|SQUASHFS error|Kernel panic|worker query timed out|File system check failed|ZUNO_RESCUE_FS REFUSED|EXT4-fs error|I/O error|Oops:',f.read_text(errors='replace')),'fault '+str(f))
        logs[str(f.relative_to(out))]=sha(f)
    need(logs,'guest records')
    write(out/'verified.json',dict(arch=arch,index=ipin,cms=cpin,candidate=cid,release=False,physical_arm64='pending',
          rescue=assets[img],signature=signer['signature'],update_sha256=assets[bundle],transcripts=logs,verified_boots=checks,**kwargs))

paths={
 'slotr4liveclean':{'seed/boot.log':'A','cold/boot.log':'A'},
 'slotr4livepicker':{'first-update/boot.log':'A','first-update-B/boot.log':'B','read-files/boot.log':'B'},
 'slotr4liverevert':{'operator/control.log':'B','restored/boot.log':'A','files-A/boot.log':'A'}}
def check_boot(log,slot,roots):
    size=2**30 if slot=='A' else roots['size']
    t=trace(log,['GRUB_SELECT slot='+slot,f'ZUNO_ROOT BEGIN slot={slot} bytes={size}',
                 f'ZUNO_ROOT VERIFIED slot={slot} bytes={size} sha256={roots[slot]}','Running /scripts/local-bottom',
                 'M12_BOOT_TRIAL slot='+slot,'M12_ENCRYPTED_STATE_UNLOCKED','HEALTHY slot='+slot,'reboot: Power down'])
    need(t.count('ZUNO_ROOT VERIFIED')==1 and t.count('GRUB_SELECT slot=')==1 and not re.search(
         'fsck.squashfs|ZUNO_ROOT REFUSED|ZUNO_ROOT BLOCKED|oom-kill|reboot: Restarting system',t),'root check '+str(log))
