"""Use only verified rescue templates and the R2-indexed updates. No R3 index exists yet."""
from core06_files import *
from core06_r3_public import *
need(arch in arches and not os.path.lexists(work),'fresh target')
seal,meta=prior_job('seal',arch)
signer=auth()[arch]
package=scratch/seal.name
img,bundle=media(arch),update(arch)
record=refs[arch]
manifest=record['update']['manifest_sha256']
res=dict(record['rescue'],signed_pin_sha256=signer['pin'],cms_sha256=signer['signature'],
         template_sha256=signer['template'],sealed_installer_sha256=meta['sealed']['sha256'])
need(meta['request']==request_id and meta['signer']==signer and meta['file']==str(package/img) and
     sha(seal/'seal.log')==meta['log'] and meta['bundle']==assets[bundle]==record['update']['bundle_sha256']
     and meta['partition']==root_for(arch)[1]['A']['partition_sha256'],'installer identity')
# Local R3 media map, kept separate from the R2 index.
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
    job,val=prior_job(step,arch)
    disk=scratch/job.name/arch/(name+'.qcow2')
    need(val['request']==request_id and val['seal']==seal.name and val['rescue']==assets[img]
         and val['signature']==signer['signature'] and stable(disk)==val['disk'],'R3 parent')
    return job,val,disk
def finish(**data):
    import core06_r3
    check_sources()
    for f in out.rglob('*.log'):
        need(not re.search('Memory cgroup out of memory|Killed process|oom-kill|SQUASHFS error|Kernel panic|worker query timed out|File system check failed|ZUNO_RESCUE_FS REFUSED|EXT4-fs error|I/O error|Oops:',f.read_text(errors='replace')),'fault '+str(f))
    core06_r3.finish(request=request_id,seal=seal.name,rescue=assets[img],signature=signer['signature'],**data)
