"""Build a two-file delta from the signed, confirmed R2 B on a private child."""
from f18_desktop import *
from f18_vm import assemble
import base64,configparser
def validate(art,abi):
    m=(art/'update-manifest.raucm').read_bytes()
    cfg=configparser.ConfigParser(interpolation=None)
    cfg.read_string(m.decode())
    need(cfg.sections()==['update','bundle','image.rootfs'] and not cfg.defaults(),'manifest shape')
    need(dict(cfg['update'])==dict(compatible=f'zunoos-managed-alpha-{abi}-update',version='1.3.19'),'identity')
    image=art/'preview.squashfs'
    need(dict(cfg['image.rootfs'])==dict(size=str(image.stat().st_size),filename='rootfs.squashfs',sha256=sha(image)),'payload')
    b=cfg['bundle']
    need(set(b)=={'format','verity-salt','verity-size','verity-hash'} and b['format']=='verity','bundle')
    salt=bytes.fromhex(b['verity-salt'])
    with (art/'construction.raucb').open('rb') as f:
        end=f.seek(-8,2)
        n=int.from_bytes(f.read(8),'big')
        length=end-n-int(b['verity-size'])
        need(0<n<=65536 and length>0 and length%4096==0 and len(salt)==32,'layout')
        f.seek(0)
        def blockhash(block):
            need(len(block)==4096,'block')
            return hashlib.sha256(salt+block).digest()
        level=b''.join(blockhash(f.read(4096)) for i in range(length//4096))
        tree=b''
        while len(level)>32:
            level+=bytes(-len(level)%4096)
            tree=level+tree
            level=b''.join(blockhash(level[i:i+4096]) for i in range(0,len(level),4096))
        need(level.hex()==b['verity-hash'] and len(tree)==int(b['verity-size']) and f.read(len(tree))==tree,'verity hash tree')
        decoded=subprocess.check_output([openssl,'cms','-verify','-binary','-inform','DER','-noverify'],input=f.read(n))
        need(decoded==m,'construction CMS')
    return {p.name:dict(sha256=sha(p),size=p.stat().st_size) for p in art.iterdir()}
def build():
    need(arch in arches and scratch.resolve()==scratch,'target')
    inv,_=inputs()
    record=inv[arch]
    pick=completed('picker',arch)
    before=read(pick/'verified.json')
    src=root/pick.name/arch/'first-update-B.qcow2'
    need(src.resolve()==src and not src.stat().st_mode&0o222 and stamp(src)==before['disk'],'confirmed source')
    need(before['index']==ipin and before['confirmed_B']['prefix_sha256']==record['root_sha256'],'B hash')
    prev=completed('confirmreport','both')
    config=scripts.parent/'config/updates'
    drop=config/'zuno-update-health.service.d/20-rauc-ready.conf'
    helper=config/'install-confirmation.sh'
    need(sha(drop)==read(prev/'measurements.json')['dropin_sha256']=='14bc144c7bd61d453cabed7b02c978787491a7e3bd5345fa71c74167c6e134d1','tested fix')
    need(sha(helper)==sha(prev/'source'/helper.name),'tested installer')
    path=scratch/task
    path.mkdir(parents=True)
    art=path/'artifacts'
    art.mkdir()
    disk=path/'preview.qcow2'
    subprocess.run(['qemu-img','create','-q','-f','qcow2','-F','qcow2','-b',src,disk],check=True)
    def encode(p):return base64.b64encode(p.read_bytes()).decode()
    cmd=(scripts/'slot-confirm-1319.sh').read_text()
    for key,value in dict(ARCH=arch,BROOT=before['confirmed_B']['partition_sha256'],AROOT=before['initial_A']['partition_sha256'],
          B_BYTES=record['root_bytes'],B_HASH=record['root_sha256'],SCRIPT=encode(helper),CONFIG=encode(drop),
          DIGEST=sha(drop),PACK=encode(scripts/'pack-dpkg-backup-update.sh')).items():
        cmd=cmd.replace('@'+key+'@',str(value))
    write(out/'assembly.sh',cmd)
    print('R2 source authenticated',arch,flush=True)
    log=assemble(cmd,[(disk,'qcow2','slot1319')],out/'assembly.log',export=art)
    need('SLOT1319_READY' in log.splitlines() and 'ORDER=A B' in log.splitlines(),'assembly')
    need({p.name for p in art.iterdir()}=={'preview.squashfs','construction.raucb','update-manifest.raucm'},'exports')
    for p in [disk,*art.iterdir()]:
        need(p.is_file() and p.resolve()==p and p.stat().st_nlink==1,'artifact')
        p.chmod(0o400)
    lineage(disk,src)
    subprocess.run(['qemu-img','check','-q',disk],check=True)
    results=validate(art,arch)
    image=results['preview.squashfs']
    need(image['sha256'] in log and image['size']<record['root_bytes']+1048576,'root size and hash')
    print('Bundle and verity tree verified',image,flush=True)
    a=hash_root(disk,path,image['size'],'A')
    b=hash_root(disk,path,record['root_bytes'],'B')
    h=hashlib.sha256()
    with (art/'preview.squashfs').open('rb') as stream:
        while chunk:=stream.read(1048576):h.update(chunk)
    remaining=a['bytes']-image['size']
    while remaining>0:
        n=min(1048576,remaining)
        h.update(bytes(n))
        remaining-=n
    need(a['prefix_sha256']==image['sha256'] and a['partition_sha256']==h.hexdigest() and
         h.hexdigest()+'  /dev/vdb4' in log and b==before['confirmed_B'] and stamp(src)==before['disk'],'partition readback')
    write(out/'update-manifest.raucm',(art/'update-manifest.raucm').read_text())
    write(out/'verified.json',dict(arch=arch,version='1.3.19',parent_index=ipin,parent_cms=cpin,parent=str(src),original=record['root_bytes'],
         patch=sha(drop),artifacts=results,A=a,B=b,preview=stamp(disk),assembly=sha(out/'assembly.log')))
    print('PASS',arch,'candidate A and unchanged signed B')
if __name__=='__main__':build()
