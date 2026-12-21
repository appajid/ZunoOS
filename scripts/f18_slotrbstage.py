from core06_r2 import *
inv,assets=parent_info()
need(arch=='both' and shutil.disk_usage(sea).free>35*2**30 and not os.path.lexists(r2),'location')
work.mkdir()
rows={}
for cpu in ('arm64','amd64'):
    binary,h=tool(cpu)
    folder=work/'media'/cpu
    folder.mkdir(parents=True)
    src=release/media(cpu)
    need(src.resolve()==src and not src.stat().st_mode&0o222,'source')
    with (work/media(cpu)).open('xb') as dest: rec=measure(src,dest)
    need(rec['sha256']==assets[media(cpu)]==inv[cpu]['rescue']['sealed_installer_sha256'],'signed parent')
    print(cpu,'authenticated rescue staged',rec['sha256'])
    path=release/update(cpu)
    before=stamp(path)
    dst=work/update(cpu)
    with path.open('rb') as a,dst.open('xb') as w:shutil.copyfileobj(a,w,1024**2)
    dst.chmod(0o400)
    need(stamp(path)==before and sha(dst)==assets[update(cpu)]==inv[cpu]['update']['bundle_sha256'],'signed update copy')
    rows[cpu]=dict(**rec,tool=h,update=assets[update(cpu)])
    print(cpu,'verified signed update and tested recovery tool')
write(out/'verified.json',dict(index=r1index,cms=r1cms,media=rows))
