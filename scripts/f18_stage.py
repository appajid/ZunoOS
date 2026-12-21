from f18_common import *
doc=authenticated()
inv=inventory()
assets={i['path']:i for i in doc['artifacts']}
print('1.3.16 r1 enrolled CMS verified')
need(shutil.disk_usage(sea).free>22*2**30,'space')
scratch.mkdir(exist_ok=True)
stage=scratch/task
stage.mkdir()
for a in arches:
    d=stage/'media'/a
    d.mkdir(parents=True)
    src=previous/media(a)
    need(not src.stat().st_mode&0o222,'writable source')
    with (stage/media(a)).open('xb') as dst:record=measure(src,dst)
    need(record['sha256']==assets[media(a)]['sha256']==inv['architectures'][a]['rescue']['sealed_installer_sha256'],'parent')
    print(a,'rescue input',record['sha256'])
    target=stage/update(a)
    with (previous/update(a)).open('rb') as r,target.open('xb') as w:shutil.copyfileobj(r,w,1024**2)
    target.chmod(0o400)
    record['update']=sha(target)
    need(record['update']==assets[update(a)]['sha256']==inv['architectures'][a]['update']['bundle_sha256'],'update')
    write(out/(a+'.json'),record)
    print(a,'update verified')
