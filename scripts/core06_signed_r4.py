"""Use only verified rescue templates and the R3-indexed updates. No R4 index exists yet."""
from core06_r4_public import *
need(arch in arches and not os.path.lexists(work),'fresh target')
seal,meta=signed_job('seal',arch)
signer=auth()[arch]
package=scratch/seal.name
img,bundle=media(arch),update(arch)
record=refs[arch]
manifest=record['update']['manifest_sha256']
res=dict(record['rescue'],signed_pin_sha256=signer['pin'],cms_sha256=signer['signature'],
         template_sha256=signer['template'],sealed_installer_sha256=meta['sealed']['sha256'])
need(meta['request']==request_id and meta['signer']==signer and meta['file']==str(package/img) and
     sha(seal/'seal.log')==meta['log'] and meta['bundle']==baseline['assets'][bundle]==record['update']['bundle_sha256']
     and meta['partition']==ref['A'],'installer identity')
# Local R4 media map, kept separate from the R3 index.
assets={img:meta['sealed']['sha256'],bundle:meta['bundle']}
def check_sources():
    need(stable(package/img)==meta['stamp'] and stable(package/bundle)==meta['update_stamp'],'sealed media')
check_sources()
def asset(key):
    path=package/key
    before=stable(path)
    need(sha(path)==assets[key] and stable(path)==before,'validated input '+key)
    return before
def previous_run(step,name):
    job,val=signed_job(step,arch)
    disk=scratch/job.name/arch/(name+'.qcow2')
    need(val['request']==request_id and val['seal']==seal.name and val['rescue']==assets[img]
         and val['signature']==signer['signature'] and stable(disk)==val['disk'],'R4 parent')
    return job,val,disk
def finish(**data):
    check_sources()
    for f in out.rglob('*.log'):
        need(not re.search('Memory cgroup out of memory|Killed process|oom-kill|SQUASHFS error|Kernel panic|worker query timed out|File system check failed|ZUNO_RESCUE_FS REFUSED|EXT4-fs error|I/O error|Oops:',f.read_text(errors='replace')),'fault '+str(f))
    checks={}
    phase=task.split('-')[0]
    if phase in ('slotr4back','slotr4retry'):
        from r4_recovery_log import verified_slots
        for name,sequence in paths[phase].items():
            log=out/arch/name/'boot.log'
            checks[name]=verified_slots(log.read_text(errors='replace'),sequence,ref)
    elif phase!='slotr4integrity':
        for name,slot in paths[phase].items():
            log=out/arch/name
            check_boot(log,slot,ref)
            checks[name]=sha(log)
    signed_receipt(verified_boots=checks,seal=seal.name,rescue=assets[img],signature=signer['signature'],**data)

paths={
 'slotr4back':{'fallback':'BA','cold-boot':'A','files-A':'A'},
 'slotr4retry':{'retry':'A','retry-B':'B','ordinary-1':'B','ordinary-2':'B'},
 'slotr4clean':{'seed/boot.log':'A','cold/boot.log':'A'},
 'slotr4picker':{'first-update/boot.log':'A','first-update-B/boot.log':'B','read-files/boot.log':'B'},
 'slotr4revert':{'operator/control.log':'B','restored/boot.log':'A','files-A/boot.log':'A'}}
def check_boot(log,slot,roots):
    size=2**30 if slot=='A' else roots['size']
    t=trace(log,['GRUB_SELECT slot='+slot,f'ZUNO_ROOT BEGIN slot={slot} bytes={size}',
                 f'ZUNO_ROOT VERIFIED slot={slot} bytes={size} sha256={roots[slot]}','Running /scripts/local-bottom',
                 'M12_BOOT_TRIAL slot='+slot,'M12_ENCRYPTED_STATE_UNLOCKED','HEALTHY slot='+slot,'reboot: Power down'])
    need(t.count('ZUNO_ROOT VERIFIED')==1 and t.count('GRUB_SELECT slot=')==1 and not re.search(
         'fsck.squashfs|ZUNO_ROOT REFUSED|ZUNO_ROOT BLOCKED|oom-kill|reboot: Restarting system',t),'root check '+str(log))
