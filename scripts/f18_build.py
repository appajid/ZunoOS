"""Rebuild a complete rescue initramfs in a new standalone staging copy."""
from f18_common import *
import base64
from f18_vm import assemble, strict_fsck
stage=completed('stage','both')
src=read(stage/(arch+'.json'))
dest=scratch/stage.name/media(arch)
need(arch in arches and dest.resolve()==dest and dest.stat().st_nlink==1 and
     dest.is_file() and (dest.stat().st_mode&0o777)==0o600 and
     not dest.samefile(previous/media(arch)),'only private regular staging files')
expected=inventory()['architectures'][arch]['rescue']
need(src['sha256']==expected['sealed_installer_sha256']==sha(dest),'staging copy digest')
print(arch,'full staged file matches authenticated image')
guard=scripts.parent/'config/installer/rescue-root-check.sh'
need(sha(guard)=='7f5e8247cf8d85a693fb58e4c4a995b57c3f3060494b7f62daf38b4853a2d98b','F17 tested guard')
old={'amd64':'a6666f5098ccd0f2b1a687b8c08d1c12d3f75824bbc35c0babc96cd5218e92da',
     'arm64':'d8406d67db52935a4e3f89c9d9690b8782ee9d697d23a3204b197cfb52781c83'}[arch]
cmd=(scripts/'f18_repack.sh').read_text().replace('@INIT@',old).replace('@ARCH@',arch).replace('@GUARD@',sha(guard)).replace('@BASE64@',base64.b64encode(guard.read_bytes()).decode())
trace=assemble(cmd,[(dest,'raw','zuno-r2-'+arch)],out/'assembly.log')
need('ZUNO_R2_INITRAMFS_CONTENT_OK' in trace and 'ZUNO_R2_REBUILT' in trace,'builder')
strict_fsck(trace,'C2ROOT')
def hashes(name):
    return re.findall('(?m)^([0-9a-f]{64})  '+re.escape(name)+'$',trace)
first,last=hashes('root/boot/initrd.img')
need(first==old and first!=last and hashes('root.before')==hashes('root.after') and len(hashes('root.before'))==1,'payload')
for p in ['root/boot/vmlinuz','root/boot/grub/grub.cfg']:
    items=hashes(p)
    need(len(items)==2 and items[0]==items[1],p)
dest.chmod(0o400)
result=measure(dest)
need(result['before_root']==src['before_root'] and result['after_root']==src['after_root'] and result['root']!=src['root'],'unexpected non-root change')
size=re.findall('(?m)^INITRD [^ ]+ ([0-9]+)$',trace)
need(len(size)==2,'sizes')
result.update(arch=arch,prior=src['sha256'],initrd=last,original_initrd=first,guard=sha(guard),initrd_sizes=list(map(int,size)),stamp=stamp(dest),file=str(dest))
write(out/'build.json',result)
print('Rebuilt',result)
