from core06_r2 import *
import tarfile
inv,assets=parent_info()
spec=inv[arch]['rescue']
staged=scratch/good('slotrbstage','both').name/media(arch)
src=result('stage','both')['media'][arch]
need(src['sha256']==assets[media(arch)] and staged.resolve()==staged,'staging path')
binary,h=tool(arch)
work.mkdir()
dest=work/'managed-alpha-rescue.img'
with dest.open('xb') as w: before=measure(staged,w)
need(all(before[k]==src[k] for k in before),'staged bytes')
need(dest.resolve()==dest and dest.stat().st_nlink==1 and not dest.samefile(staged) and not dest.samefile(release/media(arch)),'new image only')
archive=work/'binder.tar'
with tarfile.open(archive,'x') as f:f.add(binary,arcname='zuno-rescue')
cmd=(scripts/'core06_replace.sh').read_text().replace('@ARCH@',arch).replace('@INIT@',spec['initrd_sha256']).replace('@HASH@',h)
print('Building',arch,'with',h)
log=out/'assembly.log'
s=assemble(cmd,[(dest,'raw','binding-'+arch),(archive,'raw','binder-tar')],log)
strict_fsck(s,'C2ROOT')
need('BINDER_ONLY_REBUILD_OK' in s and not re.search('I/O error|EXT4-fs error|File system check failed',s),'builder output')
old,new=re.findall(r'(?m)^([a-f0-9]{64})  root/usr/bin/zuno-rescue$',s)
a,z=re.findall(r'(?m)^([a-f0-9]{64})  (?:before|after)$',s)
need(old!=new==h and a==z,'only binder')
dest.chmod(0o400)
m=measure(dest)
need(all(m[k]==src[k] for k in ('before_root','after_root','bytes')) and m['root']!=src['root'],'partition bounds')
write(out/'verified.json',dict(**m,arch=arch,prior=src['sha256'],tool=h,old=old,inventory_excluding_tool=a,
      initrd=spec['initrd_sha256'],guard=spec['guard_sha256'],stamp=stamp(dest),file=str(dest),log=sha(log)))
print('PASS',arch,'only rescue binary changed',m['sha256'])
